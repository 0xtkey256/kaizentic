"""Shared cross-agent memory powered by open-source GBrain (garrytan/gbrain, PGLite).

Every model in the Kaizentic factory (Claude Opus, Gemini Neon, Local Abliterated)
reads and writes structured evals, failure post-mortems, harness improvements, and
model routing rules into a single project-local GBrain knowledge graph.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any


WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")


def find_gbrain_bin(repo_root: Path) -> str | None:
    venv_bin = repo_root / ".venv" / "bin" / "gbrain"
    if venv_bin.is_file() and os.access(venv_bin, os.X_OK):
        return str(venv_bin)
    return shutil.which("gbrain")


class FactoryBrain:
    """Project-scoped wrapper around the real open-source `gbrain` CLI (PGLite engine)."""

    def __init__(self, repo_root: str | Path) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.state_dir = self.repo_root / ".intent-ci"
        self.brain_root = self.state_dir / "gbrain"
        self.home_dir = self.brain_root / "home"
        self.db_dir = self.brain_root / "db"
        self.pages_mirror = self.brain_root / "pages_mirror"
        self.snapshot_path = self.state_dir / "brain_snapshot.json"
        self.bin_path = find_gbrain_bin(self.repo_root)

    def _env(self) -> dict[str, str]:
        env = os.environ.copy()
        env["HOME"] = str(self.home_dir)
        return env

    def _run(self, args: list[str], *, stdin_text: str | None = None, timeout_s: int = 25) -> subprocess.CompletedProcess[str]:
        assert self.bin_path is not None
        return subprocess.run(
            [self.bin_path, *args],
            input=stdin_text,
            capture_output=True,
            text=True,
            env=self._env(),
            timeout=timeout_s,
        )

    def version(self) -> str:
        if not self.bin_path:
            return "markdown-fallback"
        try:
            r = self._run(["--version"], timeout_s=5)
            return (r.stdout or "").strip() or "gbrain"
        except Exception:
            return "gbrain"

    def ensure_init(self) -> dict[str, Any]:
        self.home_dir.mkdir(parents=True, exist_ok=True)
        self.pages_mirror.mkdir(parents=True, exist_ok=True)
        if not self.bin_path:
            return {"engine": "markdown_graph_fallback", "ok": True}
        if (self.home_dir / ".gbrain" / "config.json").is_file() or any(self.db_dir.glob("*")):
            return {"engine": "gbrain-pglite", "version": self.version(), "ok": True, "path": str(self.db_dir)}
        proc = self._run(
            [
                "init",
                "--pglite",
                "--no-embedding",
                "--non-interactive",
                "--db-only",
                "--path",
                str(self.db_dir),
                "--json",
            ],
            timeout_s=45,
        )
        ok = proc.returncode == 0
        return {
            "engine": "gbrain-pglite" if ok else "markdown_graph_fallback",
            "version": self.version(),
            "ok": ok,
            "path": str(self.db_dir),
            "stderr": "" if ok else (proc.stderr or proc.stdout)[-300:],
        }

    def put_page(self, slug: str, markdown: str) -> dict[str, Any]:
        self.ensure_init()
        clean_slug = slug.strip().strip("/")
        mirror_file = self.pages_mirror / f"{clean_slug}.md"
        mirror_file.parent.mkdir(parents=True, exist_ok=True)
        mirror_file.write_text(markdown, encoding="utf-8")
        links = sorted(set(WIKILINK_RE.findall(markdown)))
        res: dict[str, Any] = {"slug": clean_slug, "links": links, "engine": "markdown_graph_fallback"}
        if self.bin_path:
            proc = self._run(["put", clean_slug], stdin_text=markdown)
            if proc.returncode == 0:
                res["engine"] = "gbrain-pglite"
                try:
                    data = json.loads(proc.stdout)
                    res["revision"] = data.get("revision") or (data.get("outcome") or {}).get("revision")
                    res["auto_links"] = (data.get("auto_links") or (data.get("outcome") or {}).get("auto_links") or {})
                except json.JSONDecodeError:
                    pass
        return res

    def remember(self, fact: str, *, entity: str, provenance: str) -> dict[str, Any]:
        self.ensure_init()
        if not self.bin_path:
            return {"status": "fallback", "entity": entity, "fact": fact}
        proc = self._run(
            ["remember", fact, "--entity", entity, "--provenance", provenance, "--json"],
        )
        if proc.returncode == 0:
            try:
                return json.loads(proc.stdout)
            except json.JSONDecodeError:
                return {"status": "ok", "entity": entity, "fact": fact}
        return {"status": "error", "error": (proc.stderr or proc.stdout)[-240:]}

    def recall(self, entity: str | None = None, *, query: str | None = None) -> list[dict[str, Any]]:
        self.ensure_init()
        if not self.bin_path:
            return []
        args = ["recall"]
        if entity:
            args.append(entity)
        if query:
            args.extend(["--query", query])
        args.append("--json")
        proc = self._run(args)
        if proc.returncode != 0:
            return []
        try:
            data = json.loads(proc.stdout)
            facts = data.get("facts") if isinstance(data, dict) else []
            return [f for f in facts if isinstance(f, dict)]
        except json.JSONDecodeError:
            return []

    def list_pages(self) -> list[dict[str, Any]]:
        self.ensure_init()
        if self.bin_path:
            proc = self._run(["list", "--json"])
            if proc.returncode == 0:
                try:
                    rows = json.loads(proc.stdout)
                    if isinstance(rows, list):
                        return rows
                except json.JSONDecodeError:
                    pass
        pages = []
        if self.pages_mirror.is_dir():
            for p in sorted(self.pages_mirror.rglob("*.md")):
                slug = str(p.relative_to(self.pages_mirror)).removesuffix(".md")
                first = (p.read_text(encoding="utf-8").splitlines() or [slug])[0].lstrip("# ").strip()
                pages.append({"slug": slug, "title": first or slug})
        return pages

    def export_snapshot(self) -> dict[str, Any]:
        """Write a fast-read JSON snapshot of the live GBrain graph for the SSE dashboard."""
        pages = self.list_pages()
        facts = self.recall()
        edges: list[dict[str, str]] = []
        page_previews: list[dict[str, Any]] = []
        for pg in pages:
            slug = str(pg.get("slug") or "")
            mirror_file = self.pages_mirror / f"{slug}.md"
            text = mirror_file.read_text(encoding="utf-8") if mirror_file.is_file() else ""
            links = sorted(set(WIKILINK_RE.findall(text)))
            for dst in links:
                edges.append({"from": slug, "to": dst})
            page_previews.append(
                {
                    "slug": slug,
                    "title": pg.get("title") or slug,
                    "links": links,
                    "preview": "\n".join(text.splitlines()[:6])[:320],
                    "updated_at": pg.get("updated_at_iso") or pg.get("updated_at"),
                }
            )
        snap = {
            "engine": "gbrain-pglite" if self.bin_path else "markdown_graph_fallback",
            "version": self.version(),
            "generated_at": round(time.time(), 3),
            "total_pages": len(page_previews),
            "total_facts": len(facts),
            "total_edges": len(edges),
            "pages": page_previews,
            "edges": edges,
            "facts": [
                {
                    "id": f.get("id"),
                    "entity": f.get("entity_slug"),
                    "fact": f.get("fact"),
                    "source": f.get("source"),
                }
                for f in facts[-20:]
            ],
        }
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.snapshot_path.write_text(json.dumps(snap, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return snap

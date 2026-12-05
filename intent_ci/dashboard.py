"""Live telemetry dashboard for Intent CI (pure stdlib HTTP + Server-Sent Events).

    python -m intent_ci.dashboard [repo] [--host 127.0.0.1] [--port 8787]

Endpoints
    GET  /             -> ui/index.html
    GET  /api/state    -> scan + layer1 + layer2 + profiles + trace tail
    POST /api/scan     -> {"repo": "..."} -> fresh scan_repo() report
    POST /api/decide   -> {"clause": "S-2", "choice": "..."} -> resolve a Human Decision Inbox item
                          (atomic layer1.json rewrite + "## Clarifications" write-back into spec.md)
    GET  /api/events   -> SSE stream; pushes `state` whenever .intent-ci artifacts change on disk
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .cases import build_cases
from typing import Any

from .scanner import scan_repo

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
UI_INDEX = PACKAGE_ROOT / "ui" / "index.html"

TRACE_TAIL = 100
SCAN_TTL_S = 10.0
POLL_INTERVAL_S = 0.35
HEARTBEAT_S = 15.0
MAX_BODY = 64 * 1024


class DashboardServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, repo_path: str | Path, host: str, port: int) -> None:
        self.repo_path = Path(repo_path).resolve()
        self.stop_event = threading.Event()
        self._lock = threading.Lock()
        self._scan_cache: dict[str, Any] | None = None
        self._scan_at = 0.0
        self._last_good: dict[str, Any] = {}
        super().__init__((host, port), DashboardHandler)

    # ---- artifacts -------------------------------------------------------

    @property
    def state_dir(self) -> Path:
        return self.repo_path / ".intent-ci"

    def _intentci_dir(self) -> Path | None:
        for cand in (
            self.repo_path / ".kaizentic",
            self.repo_path / "examples" / "cityhall" / ".kaizentic",
            self.repo_path / ".intentci",
            self.repo_path / "examples" / "cityhall" / ".intentci",
        ):
            if (cand / "report.json").is_file():
                return cand
        return None

    def watched_files(self) -> list[Path]:
        d = self.state_dir
        files = [
            d / "trace.jsonl",
            d / "layer1.json",
            d / "layer2.json",
            d / "mcp.lock.json",
            d / "factory_eval.json",
            d / "router.json",
            d / "brain_snapshot.json",
        ]
        prof = d / "profiles"
        if prof.is_dir():
            files.extend(sorted(prof.glob("*.json")))
        ic = self._intentci_dir()
        if ic is not None:
            files.extend([ic / "report.json", ic / "decisions.json", ic / "repairs.json", ic / "kaizen.jsonl"])
        return files

    def signature(self) -> dict[str, tuple[int, int]]:
        sig: dict[str, tuple[int, int]] = {}
        for p in self.watched_files():
            try:
                st = p.stat()
            except OSError:
                continue
            try:
                rel = str(p.relative_to(self.state_dir))
            except ValueError:
                rel = str(p.relative_to(self.repo_path))
            sig[rel] = (st.st_mtime_ns, st.st_size)
        return sig

    def _read_json(self, path: Path) -> Any:
        """Parse JSON; on a torn mid-write read, fall back to the last good parse."""
        key = str(path)
        if not path.is_file():
            self._last_good.pop(key, None)
            return None
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            return self._last_good.get(key)
        self._last_good[key] = data
        return data

    def read_trace(self, limit: int = TRACE_TAIL) -> list[dict[str, Any]]:
        path = self.state_dir / "trace.jsonl"
        if not path.is_file():
            # Fresh clone: fall back to the committed trace of the recorded probe run.
            path = self.state_dir / "probe_trace.jsonl"
            if not path.is_file():
                return []
        try:
            with path.open("rb") as f:
                f.seek(0, 2)
                size = f.tell()
                window = 256 * 1024
                f.seek(max(0, size - window))
                blob = f.read()
        except OSError:
            return []
        lines = blob.decode("utf-8", errors="replace").splitlines()
        if size > window and lines:
            lines = lines[1:]  # first line is likely truncated
        events: list[dict[str, Any]] = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue  # partially flushed final line
            if isinstance(ev, dict):
                events.append(ev)
        return events[-limit:]

    def read_profiles(self) -> dict[str, Any]:
        prof = self.state_dir / "profiles"
        out: dict[str, Any] = {}
        if not prof.is_dir():
            return out
        for p in sorted(prof.glob("*.json")):
            data = self._read_json(p)
            if data is not None:
                out[p.stem] = data
        return out

    # ---- scan ------------------------------------------------------------

    def scan(self, repo: str | Path | None = None, force: bool = False) -> dict[str, Any]:
        target = Path(repo).expanduser().resolve() if repo else self.repo_path
        with self._lock:
            fresh = (
                self._scan_cache is not None
                and self._scan_cache.get("repo") == str(target)
                and time.time() - self._scan_at < SCAN_TTL_S
            )
            if fresh and not force:
                return self._scan_cache  # type: ignore[return-value]
        t0 = time.perf_counter()
        report = scan_repo(target)
        report["elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        report["scanned_at"] = round(time.time(), 3)
        with self._lock:
            self._scan_cache = report
            self._scan_at = time.time()
        return report

    def cached_scan(self) -> dict[str, Any]:
        """Last scan for whichever repo was scanned most recently (refreshing the default if stale)."""
        with self._lock:
            cached = self._scan_cache
        if cached is not None and cached.get("repo") != str(self.repo_path):
            return cached  # user scanned another repo from the UI; keep showing it
        return self.scan()

    def read_mcp_lock(self) -> dict[str, Any] | None:
        """Summarise .intent-ci/mcp.lock.json ({server: {command, tool_hashes}}) as pinned server/tool counts."""
        lock = self._read_json(self.state_dir / "mcp.lock.json")
        if not isinstance(lock, dict):
            return None
        servers: dict[str, int] = {}
        for name, entry in lock.items():
            hashes = entry.get("tool_hashes") if isinstance(entry, dict) else None
            servers[str(name)] = len(hashes) if isinstance(hashes, dict) else 0
        return {"servers": len(servers), "tools": sum(servers.values()), "per_server": servers}

    # ---- human decisions -------------------------------------------------

    def spec_path(self) -> Path | None:
        for cand in (self.repo_path / "demo_cityhall" / "spec.md", self.repo_path / "spec.md"):
            if cand.is_file():
                return cand
        return None

    def read_layer1(self) -> dict[str, Any] | None:
        direct = self._read_json(self.state_dir / "layer1.json")
        if isinstance(direct, dict):
            return direct
        ic = self._intentci_dir()
        if ic is None:
            return None
        rep = self._read_json(ic / "report.json")
        if not isinstance(rep, dict):
            return None
        decisions = self._read_json(ic / "decisions.json")
        if not isinstance(decisions, dict):
            decisions = {}
        repairs = self._read_json(ic / "repairs.json")

        clauses: list[dict[str, Any]] = []
        inbox_items: list[dict[str, Any]] = []
        verdict_map = {"holds": "PASS", "violated": "VIOLATED", "disputed": "AMBIGUOUS", "broken": "VIOLATED", "untested": "PENDING"}

        for v in rep.get("verdicts") or []:
            if not isinstance(v, dict):
                continue
            cid = str(v.get("clause_id") or "")
            overall = str(v.get("overall") or "untested")
            status = verdict_map.get(overall, overall.upper())
            dec = decisions.get(cid)
            ce_map = v.get("counterexamples") or {}
            first_ce = None
            for items in ce_map.values():
                if isinstance(items, list) and items:
                    first_ce = str(items[0])
                    break
            entry: dict[str, Any] = {
                "id": cid,
                "text": str(v.get("text") or ""),
                "status": status,
            }
            if dec and isinstance(dec, dict):
                entry["status"] = "RESOLVED"
                entry["decision"] = str(dec.get("note") or f"Variant {dec.get('keep_variant')}")
            elif first_ce and status == "VIOLATED":
                clean_ce = first_ce
                if " — " in clean_ce:
                    clean_ce = clean_ce.split(" — ", 1)[1].strip()
                    clean_ce = re.sub(r"^[A-Z]+-\d+(?:\.\d+)?:\s*", "", clean_ce)
                clean_ce = re.sub(r":\s*\{.*$", "", clean_ce).strip()
                if len(clean_ce) > 115:
                    clean_ce = clean_ce[:112].rsplit(" ", 1)[0] + "…"
                entry["counterexample"] = clean_ce
                entry["counterexample_raw"] = first_ce
            clauses.append(entry)

        for item in rep.get("inbox") or []:
            if not isinstance(item, dict):
                continue
            cid = str(item.get("clause_id") or "")
            if cid in decisions:
                continue
            readings = item.get("readings") or {}
            options: list[str] = []
            for vnum in sorted(readings.keys(), key=lambda x: int(x) if str(x).isdigit() else 99):
                note = str((readings[vnum] or {}).get("note") or f"Variant {vnum}")
                clean_note = note.removeprefix("Reading:").strip()
                options.append(f"v{vnum}: {clean_note}")
            inbox_items.append(
                {
                    "clause": cid,
                    "question": str(item.get("question") or item.get("clause") or ""),
                    "context": str(item.get("clause") or ""),
                    "options": options,
                }
            )

        cov = rep.get("coverage") or self._read_json(ic / "coverage.json") or {}
        suites = cov.get("suites") or {}
        unit_cov = (suites.get("unit_tests") or {}).get("coverage_pct")
        intent_cov = (suites.get("intent") or {}).get("coverage_pct")
        return {
            "source": "intentci",
            "spec": str(rep.get("spec") or ""),
            "spec_dir": str(ic.parent),
            "clauses": clauses,
            "human_decisions": inbox_items,
            "intent_coverage": _coverage(clauses, 100.0),
            "mutation_coverage": {
                "unit_tests_pct": unit_cov,
                "intent_pct": intent_cov,
                "mutants_live": cov.get("mutants_live"),
            },
            "repairs": repairs if isinstance(repairs, list) else [],
        }

    def decide(self, clause: str, choice: str) -> tuple[dict[str, Any], str | None]:
        """Resolve one ambiguous clause; returns (updated layer1, spec path written or None)."""
        path = self.state_dir / "layer1.json"
        if path.is_file():
            with self._lock:
                try:
                    l1 = json.loads(path.read_text(encoding="utf-8"))
                except FileNotFoundError:
                    raise LookupError("layer1.json not found") from None
                if not isinstance(l1, dict):
                    raise ValueError("layer1.json is not a JSON object")
                clauses = l1.get("clauses")
                if not isinstance(clauses, list):
                    raise LookupError("layer1.json has no clauses list")
                target = next((c for c in clauses if isinstance(c, dict) and str(c.get("id")) == clause), None)
                if target is None:
                    raise LookupError(f"unknown clause: {clause}")
                target["status"] = "RESOLVED"
                target["decision"] = choice
                target.pop("question", None)
                decisions = l1.get("human_decisions")
                if isinstance(decisions, list):
                    l1["human_decisions"] = [
                        d for d in decisions if not (isinstance(d, dict) and str(d.get("clause")) == clause)
                    ]
                l1["intent_coverage"] = _coverage(clauses, l1.get("intent_coverage"))
                _atomic_write(path, json.dumps(l1, indent=2, ensure_ascii=False) + "\n")
                self._last_good[str(path)] = l1
                spec = self.spec_path()
                if spec is not None:
                    _write_clarification(spec, f"- [Decision {clause}] {choice}")
            return l1, (str(spec) if spec else None)

        ic = self._intentci_dir()
        if ic is None:
            raise LookupError("layer1.json not found")
        with self._lock:
            rep = self._read_json(ic / "report.json")
            verdicts = (rep or {}).get("verdicts") or []
            if not any(isinstance(v, dict) and str(v.get("clause_id")) == clause for v in verdicts):
                raise LookupError(f"unknown clause: {clause}")
            dec_path = ic / "decisions.json"
            decisions = self._read_json(dec_path)
            if not isinstance(decisions, dict):
                decisions = {}
            keep = 1
            note = choice
            if choice.startswith("v") and ":" in choice:
                head, rest = choice.split(":", 1)
                if head[1:].isdigit():
                    keep = int(head[1:])
                    note = rest.strip()
            decisions[clause] = {"keep_variant": keep, "note": note}
            _atomic_write(dec_path, json.dumps(decisions, indent=2, ensure_ascii=False) + "\n")
            self._last_good[str(dec_path)] = decisions
            clar = ic.parent / "spec.clarifications.md"
            header = "# Clarifications (decided by humans via Kaizentic)\n\n"
            existing_text = clar.read_text(encoding="utf-8") if clar.is_file() else header
            line = f"- **{clause}**: {note}"
            if line not in existing_text:
                if not existing_text.endswith("\n"):
                    existing_text += "\n"
                _atomic_write(clar, existing_text + line + "\n")
            updated = self.read_layer1()
            assert updated is not None
            return updated, str(clar)

    def recheck_spec(self, mutate: bool = False) -> dict[str, Any]:
        """Re-run Kaizentic spec split + check/all in examples/cityhall (or root)."""
        ic = self._intentci_dir()
        if ic is None:
            cand = self.repo_path / "examples" / "cityhall"
            if not (cand / "kaizentic.toml").is_file():
                raise LookupError("no kaizentic project found")
            proj_dir = cand
        else:
            proj_dir = ic.parent
        env = os.environ.copy()
        env["PYTHONPATH"] = f"{self.repo_path}{os.pathsep}{env.get('PYTHONPATH', '')}".rstrip(os.pathsep)
        with self._lock:
            subprocess.run(
                [sys.executable, "-m", "kaizentic.cli", "split"],
                cwd=str(proj_dir),
                env=env,
                check=True,
                capture_output=True,
                text=True,
                timeout=30,
            )
            cmd = [sys.executable, "-m", "kaizentic.cli", "all"]
            if not mutate:
                cmd.append("--no-mutate")
            proc = subprocess.run(
                cmd,
                cwd=str(proj_dir),
                env=env,
                capture_output=True,
                text=True,
                timeout=60,
            )
            # Jidoka exit code 1 means violations were found (expected); anything else is an error.
            if proc.returncode not in (0, 1):
                raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or f"kaizentic exited {proc.returncode}")
            updated = self.read_layer1()
            assert updated is not None
            return updated

    def add_rule(self, rule_text: str) -> tuple[dict[str, Any], str]:
        """Append a new user requirement/article to ordinance.md (or spec.md) and re-split/check."""
        ic = self._intentci_dir()
        proj_dir = ic.parent if ic is not None else (self.repo_path / "examples" / "cityhall")
        ordinance = proj_dir / "ordinance.md"
        if not ordinance.is_file():
            spec = self.spec_path()
            if spec is None:
                raise LookupError("no ordinance.md or spec.md found")
            _write_clarification(spec, f"- [User Rule] {rule_text}")
            l1 = self.read_layer1() or {}
            return l1, str(spec)
        with self._lock:
            text = ordinance.read_text(encoding="utf-8")
            nums = [int(m.group(1)) for m in re.finditer(r"(?m)^(\d+)\.\s+", text)]
            next_num = (max(nums) + 1) if nums else 1
            body = rule_text.strip()
            if body and body[-1] not in ".!?。":
                body += "."
            if not text.endswith("\n"):
                text += "\n"
            _atomic_write(ordinance, f"{text}\n{next_num}. {body}\n")
        updated = self.recheck_spec(mutate=False)
        return updated, str(ordinance)

    def _cityhall_dir(self) -> Path:
        ic = self._intentci_dir()
        if ic is not None and (ic.parent / "checker.py").is_file():
            return ic.parent
        cand = self.repo_path / "examples" / "cityhall"
        if (cand / "checker.py").is_file():
            return cand
        raise LookupError("City Hall checker.py not found")

    def check_permit(self, app: dict[str, Any]) -> dict[str, Any]:
        """Run the live City Hall checker.py vs reference_checker.py on one permit application."""
        proj = self._cityhall_dir()

        def _load_review(path: Path, name: str):
            spec = importlib.util.spec_from_file_location(name, path)
            assert spec is not None and spec.loader is not None
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod.review

        checker_fn = _load_review(proj / "checker.py", "_kaizentic_live_checker")
        checker_res = checker_fn(app)
        ref_path = proj / "reference_checker.py"
        ref_res = _load_review(ref_path, "_kaizentic_live_ref")(app) if ref_path.is_file() else None
        agent_path = proj / "checker.agent.py"
        repaired = bool(
            agent_path.is_file() and (proj / "checker.py").read_bytes() != agent_path.read_bytes()
        )
        return {
            "app": app,
            "checker": checker_res,
            "reference": ref_res,
            "matches_law": (checker_res == ref_res) if ref_res is not None else None,
            "repaired": repaired,
        }

    def repair_spec(self) -> tuple[dict[str, Any], list[Any]]:
        """Run Kaizentic repair + re-check in examples/cityhall so violated clauses flip green live."""
        proj = self._cityhall_dir()
        env = os.environ.copy()
        env["PYTHONPATH"] = f"{self.repo_path}{os.pathsep}{env.get('PYTHONPATH', '')}".rstrip(os.pathsep)
        with self._lock:
            proc = subprocess.run(
                [sys.executable, "-m", "kaizentic.cli", "repair"],
                cwd=str(proj),
                env=env,
                capture_output=True,
                text=True,
                timeout=240,
            )
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or f"repair exited {proc.returncode}")
            check_proc = subprocess.run(
                [sys.executable, "-m", "kaizentic.cli", "check"],
                cwd=str(proj),
                env=env,
                capture_output=True,
                text=True,
                timeout=90,
            )
            if check_proc.returncode not in (0, 1):
                raise RuntimeError(check_proc.stderr.strip() or f"check exited {check_proc.returncode}")
            updated = self.read_layer1()
            assert updated is not None
            repairs = updated.get("repairs") if isinstance(updated.get("repairs"), list) else []
            return updated, repairs

    def reset_demo(self) -> dict[str, Any]:
        """Reset City Hall checker.py back to checker.agent.py and clear human decisions for a clean demo take."""
        proj = self._cityhall_dir()
        agent = proj / "checker.agent.py"
        if not agent.is_file():
            raise LookupError("checker.agent.py not found")
        env = os.environ.copy()
        env["PYTHONPATH"] = f"{self.repo_path}{os.pathsep}{env.get('PYTHONPATH', '')}".rstrip(os.pathsep)
        with self._lock:
            shutil.copyfile(agent, proj / "checker.py")
            ic = proj / ".kaizentic"
            for name in ("decisions.json", "repairs.json", "kaizen.jsonl"):
                p = ic / name
                if p.exists():
                    p.unlink()
            clar = proj / "spec.clarifications.md"
            if clar.exists():
                clar.unlink()
            check_proc = subprocess.run(
                [sys.executable, "-m", "kaizentic.cli", "check"],
                cwd=str(proj),
                env=env,
                capture_output=True,
                text=True,
                timeout=90,
            )
            if check_proc.returncode not in (0, 1):
                raise RuntimeError(check_proc.stderr.strip() or f"check exited {check_proc.returncode}")
            updated = self.read_layer1()
            assert updated is not None
            return updated

    def build_state(self, scan: dict[str, Any] | None = None) -> dict[str, Any]:
        d = self.state_dir
        return {
            "repo": str(self.repo_path),
            "generated_at": round(time.time(), 3),
            "scan": scan if scan is not None else self.cached_scan(),
            "layer1": self.read_layer1(),
            "layer2": self._read_json(d / "layer2.json"),
            "factory_eval": self._read_json(d / "factory_eval.json"),
            "router": self._read_json(d / "router.json"),
            "gbrain": self._read_json(d / "brain_snapshot.json"),
            "profiles": self.read_profiles(),
            "trace": self.read_trace(),
            "mcp_lock": self.read_mcp_lock(),
            "story": build_cases(self.repo_path, d),
            "files": {k: {"mtime_ns": v[0], "size": v[1]} for k, v in self.signature().items()},
        }

    def shutdown(self) -> None:
        self.stop_event.set()
        super().shutdown()


_SATISFIED = {"PASS", "PASSED", "OK", "RESOLVED", "FIXED"}


def _coverage(clauses: list[Any], previous: Any) -> float:
    """Share of clauses passing or resolved (never counting VIOLATED/AMBIGUOUS/PENDING), on the file's existing scale."""
    items = [c for c in clauses if isinstance(c, dict)]
    if not items:
        return 0.0
    satisfied = sum(1 for c in items if str(c.get("status") or "").upper() in _SATISFIED)
    ratio = satisfied / len(items)
    if isinstance(previous, (int, float)) and not isinstance(previous, bool) and previous > 1:
        return round(ratio * 100, 1)
    return round(ratio, 4)


def _atomic_write(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _write_clarification(spec: Path, line: str) -> None:
    """Append `line` under a `## Clarifications` section (creating it at EOF if missing)."""
    text = spec.read_text(encoding="utf-8")
    lines = text.splitlines()
    head = next((i for i, ln in enumerate(lines) if re.match(r"^##\s+Clarifications\s*$", ln.strip(), re.I)), None)
    if head is None:
        while lines and not lines[-1].strip():
            lines.pop()
        lines += ([""] if lines else []) + ["## Clarifications", "", line]
    else:
        end = next((j for j in range(head + 1, len(lines)) if re.match(r"^#{1,2}\s", lines[j])), len(lines))
        section = lines[head + 1 : end]
        if line in (s.strip() for s in section):
            return
        insert = end
        while insert > head + 1 and not lines[insert - 1].strip():
            insert -= 1
        if insert == head + 1:
            lines[insert:insert] = ["", line]
        else:
            lines.insert(insert, line)
    _atomic_write(spec, "\n".join(lines) + "\n")


class DashboardHandler(BaseHTTPRequestHandler):
    server: DashboardServer
    server_version = "IntentCI-Dashboard/0.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass

    # ---- helpers ---------------------------------------------------------

    def _send_bytes(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, obj: Any) -> None:
        self._send_bytes(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _error(self, status: int, message: str) -> None:
        self._send_json(status, {"error": message})

    # ---- routes ----------------------------------------------------------

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        try:
            if path in ("/", "/index.html"):
                if not UI_INDEX.is_file():
                    return self._error(HTTPStatus.NOT_FOUND, f"missing {UI_INDEX}")
                return self._send_bytes(HTTPStatus.OK, UI_INDEX.read_bytes(), "text/html; charset=utf-8")
            if path == "/api/state":
                return self._send_json(HTTPStatus.OK, self.server.build_state())
            if path == "/api/events":
                return self._stream_events()
            if path == "/favicon.ico":
                return self._send_bytes(HTTPStatus.NO_CONTENT, b"", "image/x-icon")
            return self._error(HTTPStatus.NOT_FOUND, "not found")
        except (BrokenPipeError, ConnectionResetError):
            return

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        if path not in (
            "/api/scan",
            "/api/decide",
            "/api/recheck",
            "/api/add-rule",
            "/api/permit-check",
            "/api/repair",
            "/api/reset-demo",
            "/api/brain-recall",
        ):
            return self._error(HTTPStatus.NOT_FOUND, "not found")
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            return self._error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "body too large")
        raw = self.rfile.read(length) if length else b""
        payload: Any = {}
        if raw.strip():
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                return self._error(HTTPStatus.BAD_REQUEST, "body must be JSON")
        if not isinstance(payload, dict):
            return self._error(HTTPStatus.BAD_REQUEST, "body must be a JSON object")
        if path == "/api/decide":
            return self._decide(payload)
        if path == "/api/recheck":
            return self._recheck(payload)
        if path == "/api/add-rule":
            return self._add_rule(payload)
        if path == "/api/permit-check":
            return self._permit_check(payload)
        if path == "/api/repair":
            return self._repair()
        if path == "/api/reset-demo":
            return self._reset_demo()
        if path == "/api/brain-recall":
            return self._brain_recall(payload)
        repo = payload.get("repo") or None
        if repo is not None:
            if not isinstance(repo, str):
                return self._error(HTTPStatus.BAD_REQUEST, "repo must be a string")
            target = Path(repo).expanduser()
            if not target.is_absolute():
                target = self.server.repo_path / target
            if not target.is_dir():
                return self._error(HTTPStatus.BAD_REQUEST, f"not a directory: {repo}")
            repo = str(target)
        try:
            report = self.server.scan(repo, force=True)
        except Exception as exc:  # surface scanner failures to the UI instead of a dropped socket
            return self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"scan failed: {exc}")
        self._send_json(HTTPStatus.OK, report)

    def _decide(self, payload: dict[str, Any]) -> None:
        clause, choice = payload.get("clause"), payload.get("choice")
        if not isinstance(clause, str) or not clause.strip():
            return self._error(HTTPStatus.BAD_REQUEST, "clause is required")
        if not isinstance(choice, str) or not choice.strip():
            return self._error(HTTPStatus.BAD_REQUEST, "choice is required")
        choice = " ".join(choice.split())  # one clean spec line, no injected newlines
        try:
            layer1, spec = self.server.decide(clause.strip(), choice)
        except LookupError as exc:
            return self._error(HTTPStatus.NOT_FOUND, str(exc).strip("'\""))
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"decide failed: {exc}")
        self._send_json(HTTPStatus.OK, {"layer1": layer1, "spec": spec})

    def _recheck(self, payload: dict[str, Any]) -> None:
        mutate = bool(payload.get("mutate", False))
        try:
            layer1 = self.server.recheck_spec(mutate=mutate)
        except LookupError as exc:
            return self._error(HTTPStatus.NOT_FOUND, str(exc))
        except Exception as exc:
            return self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"recheck failed: {exc}")
        self._send_json(HTTPStatus.OK, {"layer1": layer1})

    def _add_rule(self, payload: dict[str, Any]) -> None:
        rule = payload.get("rule")
        if not isinstance(rule, str) or not rule.strip():
            return self._error(HTTPStatus.BAD_REQUEST, "rule is required")
        clean_rule = " ".join(rule.split())
        try:
            layer1, spec = self.server.add_rule(clean_rule)
        except LookupError as exc:
            return self._error(HTTPStatus.NOT_FOUND, str(exc))
        except Exception as exc:
            return self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"add-rule failed: {exc}")
        self._send_json(HTTPStatus.OK, {"layer1": layer1, "spec": spec})

    def _permit_check(self, payload: dict[str, Any]) -> None:
        required = (
            "zone",
            "lot_area_m2",
            "footprint_m2",
            "floor_area_m2",
            "height_m",
            "road_width_m",
            "corner_lot",
            "setback_front_m",
            "setback_side_m",
            "use",
            "dwelling_units",
            "parking_spaces",
        )
        missing = [k for k in required if k not in payload]
        if missing:
            return self._error(HTTPStatus.BAD_REQUEST, f"missing permit fields: {', '.join(missing)}")
        try:
            res = self.server.check_permit(payload)
        except LookupError as exc:
            return self._error(HTTPStatus.NOT_FOUND, str(exc))
        except Exception as exc:
            return self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"permit check failed: {exc}")
        self._send_json(HTTPStatus.OK, res)

    def _repair(self) -> None:
        try:
            layer1, repairs = self.server.repair_spec()
        except LookupError as exc:
            return self._error(HTTPStatus.NOT_FOUND, str(exc))
        except Exception as exc:
            return self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"repair failed: {exc}")
        self._send_json(HTTPStatus.OK, {"layer1": layer1, "repairs": repairs})

    def _reset_demo(self) -> None:
        try:
            layer1 = self.server.reset_demo()
        except LookupError as exc:
            return self._error(HTTPStatus.NOT_FOUND, str(exc))
        except Exception as exc:
            return self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"reset failed: {exc}")
        self._send_json(HTTPStatus.OK, {"layer1": layer1})

    def _brain_recall(self, payload: dict[str, Any]) -> None:
        from .brain import FactoryBrain

        entity = payload.get("entity")
        query = payload.get("query")
        try:
            facts = FactoryBrain(self.server.repo_path).recall(
                entity=str(entity).strip() if isinstance(entity, str) and entity.strip() else None,
                query=str(query).strip() if isinstance(query, str) and query.strip() else None,
            )
        except Exception as exc:
            return self._error(HTTPStatus.INTERNAL_SERVER_ERROR, f"gbrain recall failed: {exc}")
        self._send_json(HTTPStatus.OK, {"facts": facts})

    def _sse(self, event: str, data: Any) -> None:
        body = json.dumps(data, ensure_ascii=False)
        self.wfile.write(f"event: {event}\ndata: {body}\n\n".encode("utf-8"))
        self.wfile.flush()

    def _stream_events(self) -> None:
        srv = self.server
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        self.close_connection = True
        try:
            self.wfile.write(b"retry: 1500\n\n")
            sig = srv.signature()
            self._sse("state", {"changed": [], **srv.build_state()})
            last_write = time.monotonic()
            while not srv.stop_event.wait(POLL_INTERVAL_S):
                new_sig = srv.signature()
                if new_sig != sig:
                    changed = sorted(k for k in set(sig) | set(new_sig) if sig.get(k) != new_sig.get(k))
                    sig = new_sig
                    self._sse("state", {"changed": changed, **srv.build_state()})
                    last_write = time.monotonic()
                elif time.monotonic() - last_write > HEARTBEAT_S:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    last_write = time.monotonic()
        except (BrokenPipeError, ConnectionResetError, OSError):
            return


def create_server(repo_path: str | Path = ".", host: str = "127.0.0.1", port: int = 8787) -> DashboardServer:
    return DashboardServer(repo_path, host, port)


def serve_dashboard(repo_path: str | Path = ".", host: str = "127.0.0.1", port: int = 8787) -> None:
    srv = create_server(repo_path, host, port)
    h, p = srv.server_address[:2]
    print(f"Intent CI dashboard → http://{h}:{p}  (repo: {srv.repo_path})", flush=True)
    try:
        srv.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        srv.stop_event.set()
        srv.server_close()


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="intent-ci-dashboard", description="Intent CI live telemetry dashboard")
    ap.add_argument("repo", nargs="?", default=".")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8787)
    a = ap.parse_args(argv)
    serve_dashboard(a.repo, a.host, a.port)


if __name__ == "__main__":
    main()

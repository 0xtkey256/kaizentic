#!/usr/bin/env python3
"""Build site/ for GitHub Pages: the landing page plus the Andon board replaying the 12 recorded agent runs.

    python scripts/build_site.py               (needs the venv: kaizentic on PATH; ~5 min, 12 runs in parallel)
    python scripts/build_site.py --pages-only  (only re-copy the board page and the GIF)

Each run in findings/green-but-unasked/runs (a real model-written permit checker and its own unit tests) is set
up as a project with scripts/agent_demo.sh, then checked at every step the board can show:
    undecided   the agent's checker, nobody has answered the open question yet
    decided-K   the human chose reading K of A-3.1, the same checker checked again
    fixed-1     reading 1 chosen, the agent's recorded repair (findings/green-but-unasked/after/<run>) checked
Everything runs locally: checks are Hypothesis runs, model calls replay the committed cache. The board key, the
local paths and the user name never reach site/ (checked at the end).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FIND = REPO / "findings" / "green-but-unasked"
SITE = REPO / "site"
OUT = SITE / "data" / "agents"
FILES = ["report.json", "coverage.json", "decisions.json", "repairs.json", "kaizen.jsonl"]
MODEL = {"haiku-5-5": "Claude Haiku 5.5", "sonnet-5-5": "Claude Sonnet 5.5", "opus-5-5": "Claude Opus 5.5",
         "fable-5-2": "Claude Fable 5.2"}
# the study (12 runs, the README numbers) first, then runs added later with the same prompt and no clarification
# (Claude Fable 5.2, then other companies' models from scripts/add_models.sh)
FINDINGS = ["green-but-unasked", "green-but-unasked-fable"] + sorted(
    d.name for d in (REPO / "findings").glob("green-but-unasked-*")
    if d.is_dir() and d.name != "green-but-unasked-fable")
VENDOR = {"gpt": "OpenAI", "o3": "OpenAI", "o4": "OpenAI", "gemini": "Google", "gemma": "Google", "llama": "Meta",
          "deepseek": "DeepSeek", "qwen3": "Qwen", "qwen": "Qwen", "mistral": "Mistral", "devstral": "Mistral",
          "codestral": "Mistral", "grok": "xAI", "kimi": "Moonshot", "glm": "Z.ai"}


def label(model: str) -> str:
    """haiku-5-5 -> Claude Haiku 5.5 (MODEL); gpt-5.5 -> OpenAI GPT-5.5; gemini-4-neon -> Google Gemini 4 Neon."""
    if model in MODEL:
        return MODEL[model]
    parts = model.split("-")
    words = [p.upper() if p in ("gpt", "glm") or re.fullmatch(r"v\d+(\.\d+)?", p) else p if p[:1].isdigit()
             else p.capitalize() for p in parts]
    name = (words[0] + "-" + " ".join(words[1:])) if parts[0] in ("gpt", "glm") and len(words) > 1 else " ".join(words)
    vendor = VENDOR.get(parts[0], "")
    if vendor and words[0].lower() == vendor.lower():
        words[0] = vendor                       # deepseek -> DeepSeek
        name = " ".join(words)
    return f"{vendor} {name}".strip() if vendor and not name.lower().startswith(vendor.lower()) else name
ENV = {**os.environ, "KAIZENTIC_PROVIDER": "replay", "KAIZENTIC_NO_RUNS": "1"}


def sh(args, cwd, ok=(0, 1)):
    r = subprocess.run(args, cwd=cwd, env=ENV, capture_output=True, text=True)
    if r.returncode not in ok:
        sys.exit(f"{' '.join(map(str, args))} failed in {cwd}:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    return r


def snap(proj: Path, run: str, stage: str, scrub: list[tuple[str, str]]) -> None:
    dst = OUT / run / stage
    dst.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        src = proj / ".kaizentic" / f
        if src.exists():
            text = src.read_text()
            for a, b in scrub:
                text = text.replace(a, b)
            (dst / f).write_text(text)
        else:  # nothing recorded yet at this step: an empty file (the static site then never answers 404)
            (dst / f).write_text({"decisions.json": "{}\n", "repairs.json": "[]\n"}.get(f, ""))


def one(run: str, work: Path, find: Path = FIND) -> dict:
    base = work / run / "base"
    sh(["bash", str(REPO / "scripts" / "agent_demo.sh"), str(base), str(find / "runs" / run / "checker.py")], REPO, ok=(0,))
    scrub_base = []
    for p in {base, base.resolve()}:
        scrub_base.append((str(p), "."))
    stages = {}
    snap(base, run, "undecided", scrub_base + SCRUB)
    stages["undecided"] = "nobody has answered A-3.1 yet"
    rep = json.loads((base / ".kaizentic" / "report.json").read_text())
    item = next((it for it in rep.get("inbox", []) if it["clause_id"] == "A-3.1"), None)
    readings = sorted((item or {}).get("readings", {}), key=int)
    fix = {}
    for k in readings:
        proj = work / run / f"r{k}"
        shutil.copytree(base, proj, symlinks=True)
        scrub = [(str(p), ".") for p in {proj, proj.resolve()}] + scrub_base + SCRUB
        note = " ".join(str(item["readings"][k].get("note") or f"reading {k}").split())[:600]
        sh(["kaizentic", "decide", "A-3.1", "--keep", k, "--note", note], proj, ok=(0,))
        sh(["kaizentic", "check"], proj)
        snap(proj, run, f"decided-{k}", scrub)
        stages[f"decided-{k}"] = f"reading {k} chosen"
        after = find / "after" / run / "checker.py"
        if k == "1" and after.exists():
            shutil.copy(after, proj / "checker.py")
            sh(["kaizentic", "check"], proj)
            snap(proj, run, "fixed-1", scrub)
            stages["fixed-1"] = "the agent's recorded repair"
            fix["1"] = "fixed-1"
    return {"stages": stages, "fix": fix}


HOME = str(Path.home())
SCRUB = [(str(REPO), "kaizentic"), (str(REPO.resolve()), "kaizentic"), (HOME, "~")]


def write_pages() -> None:
    """site/board/: the same board `kaizentic andon` serves, in replay mode; site/assets/: the README GIF."""
    html = (REPO / "kaizentic" / "andon.html").read_text()
    head = '<meta charset="utf-8">'
    assert html.count(head) == 1
    html = html.replace(head, head + '\n<meta name="kaizentic-static" content="../data/">\n<meta name="kaizentic-home" content="../">', 1)
    html = html.replace("<title>Kaizentic</title>", "<title>Kaizentic · live demo: recorded coding agents</title>", 1)
    (SITE / "board").mkdir(parents=True, exist_ok=True)
    (SITE / "board" / "index.html").write_text(html)
    (SITE / "assets").mkdir(parents=True, exist_ok=True)
    shutil.copy(REPO / "docs" / "andon.gif", SITE / "assets" / "andon.gif")
    (SITE / ".nojekyll").write_text("")


def main() -> None:
    """--pages-only: copy the board and the GIF. --only NAME: rebuild just that finding's runs. Default: everything."""
    write_pages()
    if "--pages-only" in sys.argv:
        return print("site/board, site/assets written")
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    finds = [f for f in FINDINGS if (REPO / "findings" / f / "factory.json").exists()]
    todo = [(f, r["run"]) for f in finds if only in (None, f)
            for r in json.loads((REPO / "findings" / f / "factory.json").read_text())["runs"]]
    if only is None and OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)
    for _, run in todo:
        shutil.rmtree(OUT / run, ignore_errors=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        with ThreadPoolExecutor(max_workers=6) as ex:
            list(ex.map(lambda fr: one(fr[1], work, REPO / "findings" / fr[0]), todo))
    index, summary = [], None
    for f in finds:
        factory = json.loads((REPO / "findings" / f / "factory.json").read_text())
        summary = summary or factory["summary"]       # the study's numbers
        for r in factory["runs"]:
            m = re.match(r"^(.*)-(\d+)$", r["run"])
            model, n = m.group(1), int(m.group(2))
            stage_dirs = sorted(d.name for d in (OUT / r["run"]).iterdir() if d.is_dir())
            index.append({
                "id": r["run"], "model": label(model), "n": n, "finding": f,
                "own_tests": r["before_own"], "own_green": r["before_green"],
                "bare_violated": r["before_violated"], "repaired": bool(r.get("repairs")),
                "after_violated": r["after_violated"],
                "stages": {d: d for d in stage_dirs}, "fix": {"1": "fixed-1"} if "fixed-1" in stage_dirs else {},
            })
    (OUT / "index.json").write_text(json.dumps({
        "source": ", ".join(f"findings/{f}" for f in finds),
        "about": "Real coding-agent runs on the City Hall ordinance, no clarification given: the study's 12 (Claude "
                 "Haiku / Sonnet / Opus 5.5, 4 each) and runs added later with the same prompt. Checked locally by "
                 "Kaizentic; recorded, replayed here.",
        "summary": summary,
        "runs": index,
    }, indent=1) + "\n")
    # nothing private leaves the machine: no home path, no temp path, no user name
    leaks = []
    user = Path.home().name
    for f in SITE.rglob("*"):
        if f.is_file() and f.suffix in {".json", ".jsonl", ".html"}:
            t = f.read_text()
            for bad in ("/Users/", "/private/", "/var/folders", HOME, f"/{user}/"):
                if bad in t:
                    leaks.append(f"{f.relative_to(REPO)}: {bad}")
    if leaks:
        sys.exit("private paths in site/:\n" + "\n".join(sorted(set(leaks))[:20]))
    print(f"site/data/agents: {len(index)} runs, {sum(len(r['stages']) for r in index)} snapshots")


if __name__ == "__main__":
    main()

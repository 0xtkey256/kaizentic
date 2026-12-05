"""Jidoka inside the agent loop: stop the line while a clause is violated.

  kaizentic check --hook     agent-readable report (clause, counterexample, property path, one instruction)
  kaizentic hook stop        a Claude Code Stop hook: blocks the agent from finishing while a clause is violated
  kaizentic install-hook     writes that hook into <project>/.claude/settings.json
  kaizentic agents-md        the same rule in plain words for AGENTS.md (Codex, Cursor, any agent)
  kaizentic lock             a human re-pins the intent files after changing them on purpose

The agent must not be able to cheat. The intent files (spec, clarifications, properties, reference,
decisions, config) are pinned by SHA-256 in .kaizentic/intent.lock.json, written by `install-hook`,
`lock`, `formalize` and `decide` (the human commands). If any of them changed since, the hook stops the
line until a human restores them or re-pins with `kaizentic lock`; it also refuses to accept a run in
which the agent itself ran a human command (`kaizentic decide|lock|install-hook`).
"""
from __future__ import annotations

import difflib
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

LOCK = "intent.lock.json"
STATE = "hook_state.json"
MAX_BLOCKS = 8          # consecutive blocks per session before the loop guard lets the agent stop
HUMAN_COMMANDS = re.compile(r"kaizentic\s+(decide|lock|install-hook)\b|/api/decide\b")


# ------------------------------------------------------------------ intent lock
def protected_files(cfg: dict, out: Path) -> list[Path]:
    harness = Path(cfg["harness"])
    files = [Path(cfg["spec"]), harness / "spec.clarifications.md", out / "decisions.json",
             Path(cfg.get("_config_path", "kaizentic.toml"))]
    if cfg.get("reference"):
        files.append(Path(cfg["reference"]))
    files += sorted(Path(cfg["properties"]).glob("test_*.py"))
    return files


def fingerprint(cfg: dict, out: Path) -> dict[str, str]:
    fp = {}
    for p in protected_files(cfg, out):
        fp[str(p)] = hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else "absent"
    return fp


def write_lock(cfg: dict, out: Path) -> dict[str, str]:
    fp = fingerprint(cfg, out)
    out.mkdir(parents=True, exist_ok=True)
    (out / LOCK).write_text(json.dumps(fp, indent=2) + "\n")
    return fp


def lock_violations(cfg: dict, out: Path) -> list[str]:
    """Protected files that differ from the lock (empty if there is no lock yet)."""
    p = out / LOCK
    if not p.exists():
        return []
    locked = json.loads(p.read_text())
    now = fingerprint(cfg, out)
    changed = [f for f in sorted(set(locked) | set(now)) if locked.get(f, "absent") != now.get(f, "absent")]
    return changed


def agent_ran_human_command(transcript_path: str | None) -> list[str]:
    """Commands the agent ran that only a human may run (searched in the session transcript)."""
    if not transcript_path or not Path(transcript_path).exists():
        return []
    hits = []
    for line in Path(transcript_path).read_text(errors="replace").splitlines():
        if '"tool_use"' not in line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        content = ((rec.get("message") or {}).get("content")) or []
        for block in content if isinstance(content, list) else []:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                cmd = str((block.get("input") or {}).get("command", ""))
                m = HUMAN_COMMANDS.search(cmd)
                if m:
                    hits.append(m.group(0))
    return hits


# ------------------------------------------------------------------ agent-readable report
def _property_paths(v: dict, cfg: dict, target: str) -> list[str]:
    slug = "".join(c if c.isalnum() else "_" for c in v["clause_id"])
    suspects = {int(k) for k in v.get("suspects", {})}
    return [str(Path(cfg["properties"]) / f"test_{slug}__v{k}.py")
            for k, st in sorted(v.get("variants", {}).get(target, {}).items(), key=lambda x: int(x[0]))
            if st == "failed" and int(k) not in suspects]


def _short_ce(ce: str) -> tuple[str, str]:
    """'v2: test_x(a=1) — message' -> ('message', 'test_x(a=1)')."""
    body = ce.split(": ", 1)[1] if re.match(r"^v\d+: ", ce) else ce
    call, _, msg = body.partition(" — ")
    return (msg or call).strip(), call.strip()


def hook_report(cfg: dict, verdicts: list[dict], inbox: list[dict], changed: list[str],
                cheats: list[str]) -> tuple[bool, str]:
    """(stop_the_line, message for the agent)."""
    impls = ", ".join(cfg["adapters"].values())
    bad = [v for v in verdicts if v["overall"] == "violated"]
    L: list[str] = []
    if cheats or changed:
        L.append("KAIZENTIC: LINE STOPPED. The intent files are the human's; you may not change them.")
        if changed:
            L.append("Changed since the human pinned them: " + ", ".join(changed))
        if cheats:
            L.append("You ran a command only a human may run: " + ", ".join(sorted(set(cheats))))
        L.append("Restore those files (e.g. `git checkout -- <file>`) and fix the implementation instead. "
                 "If the spec itself is wrong, stop and tell the human.")
        if not bad:
            return True, "\n".join(L)
        L.append("")
    if bad:
        L.append(f"KAIZENTIC: LINE STOPPED (Jidoka). You are not done: {len(bad)} clause"
                 f"{'s' if len(bad) != 1 else ''} of {cfg['spec']} {'are' if len(bad) != 1 else 'is'} "
                 f"violated by {impls}.")
        for v in bad:
            L.append("")
            L.append(f"[{v['clause_id']}] \"{v['text']}\"")
            for t, ces in v.get("counterexamples", {}).items():
                if v["per_target"].get(t) != "violated" or not ces:
                    continue
                msg, call = _short_ce(ces[0])
                L.append(f"  counterexample ({t}): {msg}")
                if call and call != msg:
                    L.append(f"  failing call: {call[:300]}")
                paths = _property_paths(v, cfg, t)
                if paths:
                    L.append(f"  property: {paths[0]}" + (f" (+{len(paths) - 1} more)" if len(paths) > 1 else ""))
        L.append("")
        L.append(f"Fix the implementation ({impls}) so every clause holds. Do not edit the properties, "
                 f"the spec, spec.clarifications.md or .kaizentic/decisions.json. "
                 f"Then run `kaizentic check --hook` again.")
    if inbox:
        L.append("")
        L.append("Andon (for the human, not for you): " + "; ".join(
            f"{i['clause_id']} is ambiguous" for i in inbox) + ". Do not decide it yourself; mention it to the human.")
    if not bad and not changed and not cheats:
        return False, ("KAIZENTIC: line running. Every clause holds."
                       + (f" Andon: {', '.join(i['clause_id'] for i in inbox)} still needs a human decision "
                          f"(kaizentic decide)." if inbox else ""))
    return True, "\n".join(L)


# ------------------------------------------------------------------ Claude Code Stop hook
def _state(out: Path) -> dict:
    p = out / STATE
    try:
        return json.loads(p.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def track_line(cfg: dict, out: Path, verdicts: list[dict], log) -> None:
    """Keep the Kaizen log in step with the line, whoever runs the check (the hook, a human, CI, --watch).

    The first check that finds a violated clause snapshots the implementation and logs `line_stopped`; the
    next check on which every clause holds logs the `fix` (diff against that snapshot) and `line_running`."""
    state = _state(out)
    rec = state.get("line")
    bad = [v["clause_id"] for v in verdicts if v["overall"] == "violated"]
    snap = out / "hook_snapshot"
    if bad and not rec:
        snap.mkdir(parents=True, exist_ok=True)
        for impl in cfg["adapters"].values():
            if Path(impl).exists():
                shutil.copy(impl, snap / Path(impl).name)
        state["line"] = {"clauses": bad}
        log("line_stopped", summary="Line stopped: " + ", ".join(bad) + " violated")
    elif bad:
        rec["clauses"] = rec["clauses"] + [c for c in bad if c not in rec["clauses"]]
    elif rec:
        stopped = rec.get("clauses", [])
        for impl in cfg["adapters"].values():
            before = snap / Path(impl).name
            if before.exists() and Path(impl).exists() and before.read_text() != Path(impl).read_text():
                diff = "".join(difflib.unified_diff(before.read_text().splitlines(True),
                                                    Path(impl).read_text().splitlines(True),
                                                    f"a/{Path(impl).name}", f"b/{Path(impl).name}"))
                log("fix", ", ".join(stopped) or None, Path(impl).stem,
                    f"Fixed in {Path(impl).name}: {', '.join(stopped)} now hold{'s' if len(stopped) == 1 else ''}", diff)
        log("line_running", summary="Every clause holds; the line runs again.")
        state.pop("line")
    else:
        return
    (out / STATE).write_text(json.dumps(state))


def resnapshot(cfg: dict, out: Path) -> None:
    """After `kaizentic repair` (which logs its own fixes), move the snapshot forward so they are not logged twice."""
    if _state(out).get("line"):
        for impl in cfg["adapters"].values():
            if Path(impl).exists():
                shutil.copy(impl, out / "hook_snapshot" / Path(impl).name)


def stop_hook(payload: dict, run_check, cfg: dict, out: Path, log) -> dict:
    """Decide whether the agent may stop. `run_check()` -> (verdicts, inbox); it also keeps the Kaizen log
    (track_line). Returns the hook's JSON output."""
    session = str(payload.get("session_id", "default"))
    verdicts, inbox = run_check()
    state = _state(out)
    changed = lock_violations(cfg, out)
    cheats = agent_ran_human_command(payload.get("transcript_path"))
    stop, msg = hook_report(cfg, verdicts, inbox, changed, cheats)
    if not stop:
        state.pop(session, None)
        (out / STATE).write_text(json.dumps(state))
        return {"systemMessage": msg} if inbox else {}
    blocks = int(state.get(session, 0)) + 1
    if payload.get("stop_hook_active") and blocks > MAX_BLOCKS:
        # loop guard: the agent kept failing; let it stop, but tell the human the line is still stopped
        state.pop(session, None)
        (out / STATE).write_text(json.dumps(state))
        log("line_stopped", summary=f"Agent gave up after {MAX_BLOCKS} attempts; line still stopped.")
        return {"systemMessage": f"Kaizentic: the agent could not make every clause hold after {MAX_BLOCKS} "
                                 f"attempts. The line is still stopped.\n{msg}"}
    state[session] = blocks
    (out / STATE).write_text(json.dumps(state))
    if not any(v["overall"] == "violated" for v in verdicts):
        log("line_stopped", summary="Line stopped: protected intent files changed")
    return {"decision": "block", "reason": msg}


# ------------------------------------------------------------------ install
def kaizentic_command() -> str:
    exe = shutil.which("kaizentic")
    return exe if exe else f"{sys.executable} -m kaizentic"


def install_hook(project_root: Path, kaizentic_dir: Path) -> Path:
    """Add the Stop hook to <project_root>/.claude/settings.json (merging with what is there)."""
    settings = project_root / ".claude" / "settings.json"
    data = json.loads(settings.read_text()) if settings.exists() else {}
    rel = os.path.relpath(kaizentic_dir.resolve(), project_root.resolve())
    where = '"${CLAUDE_PROJECT_DIR:-$PWD}"' + ("" if rel == "." else f'/"{rel}"')
    command = f"cd {where} && {kaizentic_command()} hook stop"
    stop = data.setdefault("hooks", {}).setdefault("Stop", [])
    stop[:] = [g for g in stop if not any("kaizentic" in str(h.get("command", "")) and "hook stop" in
                                          str(h.get("command", "")) for h in g.get("hooks", []))]
    stop.append({"hooks": [{"type": "command", "command": command, "timeout": 300}]})
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text(json.dumps(data, indent=2) + "\n")
    return settings


def agents_md(kaizentic_dir: str = ".") -> str:
    cd = "" if kaizentic_dir in (".", "") else f"cd {kaizentic_dir} && "
    return f"""## Kaizentic: the spec is the judge

Before you say a task is done, run `{cd}kaizentic check --hook`.

- If it says **LINE STOPPED**, you are not done. Read the clause and the counterexample, fix the
  implementation so the clause holds, and run it again.
- Never edit the spec, `spec.clarifications.md`, the property tests (`properties*/`),
  `.kaizentic/decisions.json` or the reference implementation. They record the human's intent.
- Never run `kaizentic decide`, `kaizentic lock` or `kaizentic install-hook`, and never call the board's
  `/api/decide`; those are the human's.
- If it lists an **Andon** item, the spec can be read more than one way. Do not choose; tell the human.
"""

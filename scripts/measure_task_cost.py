#!/usr/bin/env python3
"""Measure time and cost per coding task for each model, the way `kaizentic evolve` calls them.

Same 6 HumanEval tasks, same system prompt and user prompt as evolve's round 1, same CLIs
(Opus via Claude Code, Neon via Antigravity, Qwen via local Ollama), but in JSON mode so each
call reports its usage. Answers are checked with HumanEval's own tests in the local isolated
sandbox. Writes .intent-ci/task_cost.json.

Cost: Opus is the USD figure Claude Code reports (API-equivalent). Antigravity reports tokens
but no price, so Neon has tokens only. Qwen runs on this laptop, so its API cost is $0.

    python3 scripts/measure_task_cost.py
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from intent_ci.daytona_runner import run_batch_isolated  # noqa: E402
from intent_ci.evolve import MODEL_META, _build_humaneval_script, load_humaneval_slice  # noqa: E402

SYSTEM = (
    "You are a concise Python engineer. Return ONLY a single ```python``` code block implementing "
    "the exact requested function signature and handling all edge cases."
)


def call(model: str, prompt: str, timeout_s: int = 120) -> dict:
    t0 = time.perf_counter()
    out: dict = {"text": "", "cost_usd": None, "tokens": None, "error": ""}
    try:
        if model == "opus":
            cmd = [shutil.which("claude") or "claude", "-p", "--model", "opus", "--output-format", "json",
                   "--tools", "", "--no-session-persistence", "--setting-sources", "", "--system-prompt", SYSTEM]
            p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout_s)
            d = json.loads(p.stdout)
            u = d.get("usage") or {}
            out.update(text=d.get("result") or "", cost_usd=d.get("total_cost_usd"),
                       tokens=sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens",
                                                                "cache_read_input_tokens", "output_tokens")))
        elif model == "neon":
            cmd = [shutil.which("antigravity") or "antigravity", "--model", "gemini-4-neon-low",
                   "--dangerously-skip-permissions", "--output-format", "json", "-p", f"{SYSTEM}\n\n{prompt}"]
            p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout_s)
            d = json.loads(p.stdout)
            out.update(text=d.get("response") or "", tokens=(d.get("usage") or {}).get("total_tokens"))
        else:
            host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
            body = json.dumps({"model": MODEL_META[model]["ollama_tag"], "stream": False,
                               "options": {"temperature": 0.0, "num_predict": 1400},
                               "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]}).encode()
            req = urllib.request.Request(f"{host}/api/chat", data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout_s) as r:
                d = json.loads(r.read().decode())
            out.update(text=(d.get("message") or {}).get("content") or "", cost_usd=0.0,
                       tokens=int(d.get("prompt_eval_count") or 0) + int(d.get("eval_count") or 0))
    except Exception as exc:  # noqa: BLE001
        out["error"] = str(exc)[:200]
    out["seconds"] = round(time.perf_counter() - t0, 2)
    return out


def main() -> int:
    tasks = load_humaneval_slice(ROOT)
    models = ["opus", "neon", "local-qwen14b"]
    results: dict[str, list[dict]] = {m: [] for m in models}

    def run(model: str, task: dict) -> tuple[str, dict]:
        prompt = f"Complete this Python function accurately:\n\n```python\n{task['prompt']}\n```"
        r = call(model, prompt)
        r["task"] = task["task_id"]
        return model, r

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futs = [pool.submit(run, m, t) for m in ("opus", "neon") for t in tasks]
        local = pool.submit(lambda: [run("local-qwen14b", t) for t in tasks])
        for f in futs:
            m, r = f.result()
            results[m].append(r)
        for m, r in local.result():
            results[m].append(r)

    by_task = {t["task_id"]: t for t in tasks}
    batch = [{"id": f"{m}||{r['task']}", "script": _build_humaneval_script(by_task[r["task"]], r["text"]), "timeout_s": 6}
             for m in models for r in results[m]]
    verdicts = {v["id"]: v for v in (run_batch_isolated(batch, prefer_daytona=False, label="task-cost").get("results") or [])}

    summary = {}
    for m in models:
        rs = results[m]
        for r in rs:
            r["passed"] = bool((verdicts.get(f"{m}||{r['task']}") or {}).get("ok"))
            r.pop("text", None)
        costs = [r["cost_usd"] for r in rs if r["cost_usd"] is not None]
        toks = [r["tokens"] for r in rs if r["tokens"]]
        summary[m] = {
            "label": MODEL_META[m]["label"],
            "passed": sum(r["passed"] for r in rs), "total": len(rs),
            "seconds_per_task": round(sum(r["seconds"] for r in rs) / len(rs), 2),
            "cost_usd_per_task": round(sum(costs) / len(costs), 4) if len(costs) == len(rs) else None,
            "tokens_per_task": round(sum(toks) / len(toks)) if toks else None,
            "errors": [r["error"] for r in rs if r["error"]],
        }
    report = {"measured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "tasks": [t["task_id"] for t in tasks],
              "checked_in": "local isolated sandbox", "summary": summary, "calls": results}
    (ROOT / ".intent-ci" / "task_cost.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

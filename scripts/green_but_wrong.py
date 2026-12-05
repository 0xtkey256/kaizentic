#!/usr/bin/env python3
"""Green but Wrong: do agent-written tests catch agent-written bugs?

Ask a model N times to implement the City Hall permit checker AND its own unit tests from
ordinance.md + api.md + the A-3 clarification. For each run record:
  - do its own tests pass on its own code ("green")?
  - which clauses Kaizentic finds violated (model-generated properties, validated on the reference)
  - the intent coverage of its own tests (spec mutants in mutants_llm/, applied to the reference)

  python scripts/green_but_wrong.py --models claude-haiku-5-5,claude-sonnet-5-5,claude-opus-5-5 --per-model 4
  KAIZENTIC_PROVIDER=replay python scripts/green_but_wrong.py ...   # offline, from the committed cache

Writes findings/<name>/results.json, findings/<name>.md and every generated checker + test file.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from kaizentic import ambiguity, mutate  # noqa: E402
from kaizentic.llm import LLM  # noqa: E402
from kaizentic.runner import LocalRunner, run_many  # noqa: E402
from kaizentic.split import split_rules  # noqa: E402

SYSTEM = "You are an autonomous coding agent. You write working code and the unit tests that prove it works."

PROMPT = """Build a building-permit checker for this zoning ordinance.

<ordinance>
{ordinance}
</ordinance>

Binding clarification from the city: {clarification}

<api>
{api}
</api>

Deliver two files:
1. `checker.py`: implements `review(app)` exactly as the API says. Standard library only.
2. `test_checker.py`: pytest unit tests for your checker. They must `import impl` (the test runner loads
   your checker as the module `impl`) and call `impl.review(...)`. Cover every article. Make sure they pass.

Output exactly two python code blocks: the first starts with the line `# file: checker.py`, the second with
`# file: test_checker.py`. No other text."""

FILE_BLOCK = re.compile(r"```(?:python)?\n# file: (\S+)\n(.*?)```", re.S)


def generate(llm: LLM, prompt: str, tag: str) -> dict[str, str]:
    text = llm.complete(prompt, system=SYSTEM, temperature=1.0, tag=tag)
    return {name: code for name, code in FILE_BLOCK.findall(text)}


def run_slug(model: str) -> str:
    """claude-haiku-5-5 -> haiku-5-5; openai/gpt-5 (OpenRouter style) -> gpt-5: a safe folder and board name."""
    m = model.lower().split("/")[-1].split(":")[0].replace("claude-", "")
    return re.sub(r"[^a-z0-9.\-]+", "-", m).strip("-")[:30]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--example", default="examples/cityhall")
    ap.add_argument("--models", default="claude-haiku-5-5,claude-sonnet-5-5,claude-opus-5-5")
    ap.add_argument("--per-model", type=int, default=4)
    ap.add_argument("--name", default="green-but-wrong")
    ap.add_argument("--clarification", default="Corner lots add 10 percentage points to the coverage limit "
                                                "(R1: 50% -> 60%).")
    ap.add_argument("--keep", default="A-3.1=1", help="human decisions applied to the properties: CLAUSE=variant,...")
    ap.add_argument("--max-examples", type=int, default=300)
    ap.add_argument("--note", default="", help="a paragraph placed under the headline of the markdown (@FILE reads it from FILE)")
    a = ap.parse_args()
    if a.note.startswith("@"):
        a.note = (REPO / a.note[1:]).read_text().strip()

    ex = (REPO / a.example).resolve()
    out = REPO / "findings" / a.name
    runs_dir = out / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    cfg_text = (ex / "kaizentic.toml").read_text()
    prop_dir = ex / re.search(r'^properties\s*=\s*"([^"]+)"', cfg_text, re.M).group(1)
    mut_dir = ex / re.search(r'^mutants\s*=\s*"([^"]+)"', cfg_text, re.M).group(1)
    reference = ex / re.search(r'^reference\s*=\s*"([^"]+)"', cfg_text, re.M).group(1)
    prefix = re.search(r'^clause_prefix\s*=\s*"([^"]+)"', cfg_text, re.M).group(1)
    spec = ex / re.search(r'^spec\s*=\s*"([^"]+)"', cfg_text, re.M).group(1)

    prompt = PROMPT.format(ordinance=spec.read_text(), clarification=a.clarification,
                           api=(ex / "api.md").read_text())
    jobs = [(m, k) for m in a.models.split(",") for k in range(1, a.per_model + 1)]
    cache = out / "cache"

    def gen(job):
        model, k = job
        llm = LLM(model=model, cache_dir=cache)
        try:
            files = generate(llm, prompt, tag=f"run{k}")
        except Exception as e:  # noqa: BLE001 — record and move on
            return job, {}, f"{type(e).__name__}: {e}"[:200]
        return job, files, ""

    print(f"generating {len(jobs)} checkers + tests ({a.models}) ...", flush=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        generated = list(pool.map(gen, jobs))

    rows, adapters = [], {}
    for (model, k), files, err in generated:
        rid = f"{run_slug(model)}-{k}"
        d = runs_dir / rid
        d.mkdir(exist_ok=True)
        row = {"run": rid, "model": model, "sample": k, "error": err}
        if "checker.py" not in files or "test_checker.py" not in files:
            row["error"] = err or f"missing files: {sorted(files)}"
            rows.append(row)
            continue
        (d / "checker.py").write_text(files["checker.py"])
        (d / "test_checker.py").write_text(files["test_checker.py"])
        adapters[rid] = str(d / "checker.py")
        rows.append(row)

    runner = LocalRunner(max_examples=a.max_examples)
    keep = dict(kv.split("=") for kv in a.keep.split(",") if kv)
    props = []
    for f in sorted(prop_dir.glob("test_*.py")):
        slug, v = f.stem[len("test_"):].rsplit("__v", 1)
        if any(slug == c.replace("-", "_").replace(".", "_") and v != kv for c, kv in keep.items()):
            continue
        props.append(str(f))
    clauses = split_rules(spec.read_text(), spec.name, prefix=prefix)

    print(f"Kaizentic: {len(props)} properties x {len(adapters)} checkers ...", flush=True)
    ref_run = runner.run(props, str(reference), str(ex), "reference")
    broken = ambiguity.broken_on_reference(ref_run)
    props = [f for f in props if Path(f).name not in broken]
    suspects = ambiguity.suspects_from_reference(ref_run)
    if broken:
        print(f"excluded {len(broken)} broken properties: {', '.join(sorted(broken))}", flush=True)
    runs = run_many(runner, props, adapters, str(ex), workers=6)
    verdicts = ambiguity.analyze(clauses, runs, suspects)
    mutants = mutate.load_mutants(mut_dir)

    def score(row):
        rid = row["run"]
        if rid not in adapters:
            return row
        test = str(runs_dir / rid / "test_checker.py")
        own = runner.run([test], adapters[rid], str(ex), rid)
        st = [r.status for r in own.results]
        row["own_tests"] = len(st)
        row["own_passed"] = st.count("passed")
        row["green"] = bool(st) and all(s == "passed" for s in st)
        on_ref = runner.run([test], str(reference), str(ex), "reference")
        row["own_tests_failing_on_reference"] = sum(r.status != "passed" for r in on_ref.results)
        res = mutate.run_mutation(runner, mutants, {"reference": str(reference)}, {"own": [test]}, str(ex), workers=2)
        cov = mutate.coverage(res, ["own"])
        row["own_intent_coverage"] = cov["suites"]["own"]["coverage_pct"]
        row["mutants_live"] = cov["mutants_live"]
        row["violated"] = [v.clause_id for v in verdicts if v.per_target.get(rid) == "violated"]
        row["counterexamples"] = {v.clause_id: v.counterexamples.get(rid, [""])[0] for v in verdicts
                                  if v.per_target.get(rid) == "violated"}
        return row

    print("scoring own tests (pass/fail, intent coverage) ...", flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(score, rows))

    intent_cov = mutate.coverage(mutate.run_mutation(runner, mutants, {"reference": str(reference)},
                                                     {"intent": props}, str(ex)), ["intent"])
    k_intent = intent_cov["suites"]["intent"]
    summary = {"n": len(rows), "generated": len(adapters),
               "green": sum(1 for r in rows if r.get("green")),
               "green_and_wrong": sum(1 for r in rows if r.get("green") and r.get("violated")),
               "own_coverage": [r["own_intent_coverage"] for r in rows if r.get("own_intent_coverage") is not None],
               "kaizentic_coverage": k_intent["coverage_pct"], "kaizentic_killed": k_intent["killed"],
               "mutants_live": intent_cov["mutants_live"], "properties": len(props), "broken": sorted(broken)}
    (out / "results.json").write_text(json.dumps({"summary": summary, "runs": rows}, indent=2) + "\n")
    md = to_markdown(a, summary, rows)
    (REPO / "findings" / f"{a.name}.md").write_text(md)
    print(md)
    return 0


def _ce(text: str) -> str:
    body = text.split(": ", 1)[1] if re.match(r"^v\d+: ", text) else text
    call, _, msg = body.partition(" — ")
    return (msg or call).strip()


def to_markdown(a, s: dict, rows: list[dict]) -> str:
    cov = s["own_coverage"]
    L = [f"# Green but Wrong ({a.example})", "",
         f"Generated by `python scripts/green_but_wrong.py --models {a.models} --per-model {a.per_model}` "
         f"(replay offline with `KAIZENTIC_PROVIDER=replay`). Each run: one model call that writes `checker.py` "
         f"**and** its own `test_checker.py` from the ordinance, the API and the city's clarification "
         f"(\"{a.clarification}\"). Files: "
         f"`findings/{a.name}/runs/`.", "",
         f"**{s['green']} of {s['generated']} checkers are green on their own tests. "
         f"{s['green_and_wrong']} of those {s['green']} violate the ordinance.**", "",
         *([a.note, ""] if a.note else []),
         f"Intent coverage (share of {s['mutants_live']} live spec mutants noticed): their own tests "
         + (f"mean **{statistics.mean(cov):.1f}%** (range {min(cov):g}–{max(cov):g}%)" if cov else "n/a")
         + f"; Kaizentic's {s['properties']} generated properties **{s['kaizentic_coverage']}%** "
           f"({s['kaizentic_killed']}/{s['mutants_live']}).", "",
         "| Run | Own tests | Green? | Own tests failing on the reference | Intent coverage of own tests | Kaizentic: violated clauses |",
         "| --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        if r.get("error") and "own_tests" not in r:
            L.append(f"| {r['run']} | generation failed: {r['error'][:60]} | | | | |")
            continue
        L.append(f"| {r['run']} | {r['own_passed']}/{r['own_tests']} | {'✅' if r['green'] else '❌'} | "
                 f"{r['own_tests_failing_on_reference']} | {r['own_intent_coverage']}% | "
                 f"{', '.join(r['violated']) or '—'} |")
    seen, examples = set(), []
    for r in rows:
        if not r.get("green"):
            continue
        for cid, ce in r.get("counterexamples", {}).items():
            if cid not in seen and ce:
                seen.add(cid)
                examples.append((r["run"], cid, _ce(ce)))
    if examples:
        L += ["", "## Counterexamples from green checkers", ""]
        for rid, cid, ce in examples[:3]:
            L.append(f"- **{cid}** in `{rid}` (all its own tests pass): {ce}")
    keep = ", ".join(f"{c} keep v{v}" for c, v in (kv.split("=") for kv in a.keep.split(",") if kv))
    L += ["", "Properties were validated against `reference_checker.py` first"
          + (f"; the human decisions ({keep}) are applied, so no failure above comes from those ambiguities"
             if keep else "")
          + (f"; {len(s['broken'])} property that errored on the reference was excluded "
             f"({', '.join(s['broken'])})" if s.get("broken") else "") + ".", ""]
    return "\n".join(L)


if __name__ == "__main__":
    sys.exit(main())

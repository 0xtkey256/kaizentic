#!/usr/bin/env python3
"""Before / after the factory: the same model-written checkers, bare and through Kaizentic.

Before: what the bare agent shipped (findings/<name>/runs/<run>/checker.py), judged by its own tests and by
        Kaizentic's properties (validated on the reference, human decisions applied).
After:  the factory: the human's Andon answer goes to the coding model as a clarification, and Kaizentic's
        repair loop fixes every violated clause from its counterexample, accepting a fix only if no property
        that passed before fails after. Then everything is checked again.

  python scripts/factory_before_after.py --name green-but-unasked
  KAIZENTIC_PROVIDER=replay python scripts/factory_before_after.py --name green-but-unasked   # offline

Writes findings/<name>/after/<run>/{checker.py,fix.diff}, findings/<name>/factory.json and
findings/<name>-factory.md. Model output is recorded in findings/<name>/factory-cache/.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from kaizentic import ambiguity, repair  # noqa: E402
from kaizentic.llm import LLM  # noqa: E402
from kaizentic.runner import LocalRunner  # noqa: E402
from kaizentic.split import split_rules  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--example", default="examples/cityhall")
    ap.add_argument("--name", default="green-but-unasked")
    ap.add_argument("--keep", default="A-3.1=1", help="human decisions: CLAUSE=variant,...")
    ap.add_argument("--clarification", default="A-3.1: Corner lots add 10 percentage points to the coverage "
                                               "limit (R1: 50% -> 60%).", help="the human's Andon answer")
    ap.add_argument("--max-examples", type=int, default=300)
    ap.add_argument("--max-rounds", type=int, default=3)
    a = ap.parse_args()

    ex = (REPO / a.example).resolve()
    out = REPO / "findings" / a.name
    cfg = (ex / "kaizentic.toml").read_text()
    get = lambda k: re.search(rf'^{k}\s*=\s*"([^"]+)"', cfg, re.M).group(1)  # noqa: E731
    prop_dir, reference, spec = ex / get("properties"), ex / get("reference"), ex / get("spec")
    clauses = split_rules(spec.read_text(), spec.name, prefix=get("clause_prefix"))
    by_id = {c.id: c for c in clauses}
    data = json.loads((out / "results.json").read_text())
    broken = set(data["summary"].get("broken", []))
    keep = dict(kv.split("=") for kv in a.keep.split(",") if kv)
    props = []
    for f in sorted(prop_dir.glob("test_*.py")):
        slug, v = f.stem[len("test_"):].rsplit("__v", 1)
        if f.name in broken or any(slug == c.replace("-", "_").replace(".", "_") and v != kv for c, kv in keep.items()):
            continue
        props.append(str(f))

    runner = LocalRunner(max_examples=a.max_examples)
    suspects = ambiguity.suspects_from_reference(runner.run(props, str(reference), str(ex), "reference"))

    def violated(checker: Path, rid: str) -> tuple[list[str], dict]:
        v = ambiguity.analyze(clauses, {rid: runner.run(props, str(checker), str(ex), rid)}, suspects)
        bad = [x.clause_id for x in v if x.per_target.get(rid) == "violated"]
        return bad, {x.clause_id: x.counterexamples.get(rid, [""])[0] for x in v if x.clause_id in bad}

    def own_tests(checker: Path, rid: str) -> tuple[int, int]:
        st = [r.status for r in runner.run([str(out / "runs" / rid / "test_checker.py")], str(checker), str(ex),
                                           rid).results]
        return st.count("passed"), len(st)

    def factory(row: dict) -> dict:
        rid = row["run"]
        src = out / "runs" / rid / "checker.py"
        res = {"run": rid, "before_green": row.get("green"), "before_own": [row.get("own_passed"), row.get("own_tests")],
               "before_violated": row.get("violated", []), "repairs": []}
        if not src.exists():
            return res
        if not res["before_violated"]:
            res.update(after_violated=[], after_own=res["before_own"], changed=False)
            return res
        d = out / "after" / rid
        d.mkdir(parents=True, exist_ok=True)
        fixed = d / "checker.py"
        fixed.write_text(src.read_text())
        llm = LLM(cache_dir=out / "factory-cache")
        with tempfile.TemporaryDirectory() as tmp:
            for cid in res["before_violated"]:
                r = repair.repair_clause(by_id[cid], str(fixed), props, str(ex), runner, llm, rid,
                                         a.clarification, a.max_rounds, tmp)
                last = r.attempts[-1] if r.attempts else None
                res["repairs"].append({"clause": cid, "fixed": r.fixed, "rounds": len(r.attempts),
                                       "regressions": list(last.regressions) if last else []})
        diff = "".join(difflib.unified_diff(src.read_text().splitlines(True), fixed.read_text().splitlines(True),
                                            f"a/runs/{rid}/checker.py", f"b/after/{rid}/checker.py"))
        (d / "fix.diff").write_text(diff)
        res["after_violated"], res["after_counterexamples"] = violated(fixed, rid)
        res["after_own"] = list(own_tests(fixed, rid))
        res["changed"] = bool(diff)
        return res

    print(f"factory pass over {len(data['runs'])} checkers ({len(props)} properties) ...", flush=True)
    with ThreadPoolExecutor(max_workers=5) as pool:
        rows = list(pool.map(factory, data["runs"]))
    n = sum(1 for r in rows if "after_violated" in r)
    summary = {"checkers": n,
               "bare_correct": sum(1 for r in rows if "after_violated" in r and not r["before_violated"]),
               "bare_green_but_wrong": sum(1 for r in rows if r["before_green"] and r["before_violated"]),
               "factory_correct": sum(1 for r in rows if "after_violated" in r and not r["after_violated"]),
               "repaired": sum(1 for r in rows if r.get("changed")),
               "regressions": sum(len(x["regressions"]) for r in rows for x in r["repairs"])}
    (out / "factory.json").write_text(json.dumps({"summary": summary, "runs": rows}, indent=2) + "\n")
    md = to_markdown(a, summary, rows)
    (REPO / "findings" / f"{a.name}-factory.md").write_text(md)
    print(md)
    return 0


def to_markdown(a, s: dict, rows: list[dict]) -> str:
    L = [f"# Before / after the factory ({a.name})", "",
         f"The same {s['checkers']} model-written checkers as [{a.name}.md]({a.name}.md). **Before**: what the bare "
         "agent shipped. **After**: the factory: the human's Andon answer "
         f"(\"{a.clarification}\") plus Kaizentic's repair loop on every violated clause (a fix is accepted only if "
         "no passing property breaks), then a full re-check.", "",
         f"Reproduce offline: `KAIZENTIC_PROVIDER=replay python scripts/factory_before_after.py --name {a.name}`", "",
         f"**Bare agents: {s['bare_correct']} of {s['checkers']} checkers follow the ordinance as the city decided it "
         f"({s['bare_green_but_wrong']} of the others are green on their own tests). Through the factory: "
         f"{s['factory_correct']} of {s['checkers']}, with {s['regressions']} regressions.**", "",
         "| Run | Bare agent: own tests | Bare agent: violated clauses | Factory: repair | After: violated clauses "
         "| Own tests on the fixed code |",
         "| --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        if "after_violated" not in r:
            L.append(f"| {r['run']} | (not generated) | | | | |")
            continue
        bo, ao = r["before_own"], r["after_own"]
        rep = "; ".join(f"{x['clause']} {'fixed' if x['fixed'] else 'NOT fixed'} in {x['rounds']} round(s)"
                        for x in r["repairs"]) or "not needed"
        fix = f" ([diff]({a.name}/after/{r['run']}/fix.diff))" if r.get("changed") else ""
        L.append(f"| {r['run']} | {bo[0]}/{bo[1]} {'✅' if r['before_green'] else '❌'} | "
                 f"{', '.join(r['before_violated']) or '—'} | {rep}{fix} | {', '.join(r['after_violated']) or '—'} | "
                 f"{ao[0]}/{ao[1]} |")
    wrong_tests = [r["run"] for r in rows if r.get("changed") and r["after_own"][0] < r["after_own"][1]]
    if wrong_tests:
        L += ["", f"After the fix, the bare agents' own tests fail in {len(wrong_tests)} of {s['repaired']} repaired "
              f"checkers ({', '.join(wrong_tests)}): those tests encode the reading the city rejected, so the agent's "
              "own CI would have blocked the correct code."]
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    sys.exit(main())

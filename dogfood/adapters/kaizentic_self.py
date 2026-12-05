"""Adapter: Kaizentic itself (the installed `kaizentic` package) as the implementation under test.

Each function hands plain data to the real package function and returns plain data. Nothing here
re-implements Kaizentic's logic; the only stand-ins are the coding model and the runner inside `repair`,
which replay scripted test statuses instead of calling a model or pytest (no network, deterministic).
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

from kaizentic import ambiguity as _ambiguity
from kaizentic import mutate as _mutate
from kaizentic import repair as _repair
from kaizentic import split as _split
from kaizentic.schema import Clause as _Clause
from kaizentic.schema import RunResult as _RunResult
from kaizentic.schema import TestResult as _TestResult
from kaizentic.schema import clause_slug, parse_test_name

__all__ = ["clause_slug", "parse_test_name", "split_spec", "apply_decisions", "verdict", "intent_coverage",
           "repair"]


def split_spec(spec_text: str, prefix: str = "S") -> list[dict]:
    """kaizentic.split.split_rules -> [{"id", "text", "kind", "testable"}]."""
    return [{"id": c.id, "text": c.text, "kind": c.kind, "testable": c.testable}
            for c in _split.split_rules(spec_text, "spec.md", prefix=prefix)]


def apply_decisions(prop_files: list[str], decisions: dict[str, int]) -> list[str]:
    """kaizentic.ambiguity.apply_decisions with decisions.json = {clause id: kept variant}."""
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "decisions.json"
        path.write_text(json.dumps({cid: {"keep_variant": v, "note": ""} for cid, v in decisions.items()}))
        return _ambiguity.apply_decisions(list(prop_files), path)


def _run(target: str, slug: str, statuses: dict[int, str]) -> _RunResult:
    return _RunResult(target, f"{target}.py", [
        _TestResult(f"properties/test_{slug}__v{v}.py::test_{slug}__v{v}__p", slug, v, s,
                    counterexample=f"test_{slug}__v{v}__p(x={v})" if s == "failed" else None)
        for v, s in sorted(statuses.items())])


def verdict(target: dict[int, str], reference: dict[int, str] | None = None) -> dict:
    """kaizentic.ambiguity.analyze for one clause on one implementation (+ optional reference)."""
    clause = _Clause("K-0.1", "the clause under test")
    suspects = (_ambiguity.suspects_from_reference(_run("reference", clause.slug, reference))
                if reference is not None else None)
    v = _ambiguity.analyze([clause], {"impl": _run("impl", clause.slug, target)}, suspects)[0]
    return {"overall": v.overall, "verdict": v.per_target.get("impl", "untested"),
            "suspects": sorted(v.suspects), "counterexamples": list(v.counterexamples.get("impl", []))}


def intent_coverage(base: dict[int, int], mutants: dict[str, dict[int, int]], probes: list[int],
                    killed: list[str]) -> dict:
    """kaizentic.mutate.is_equivalent + kaizentic.mutate.coverage on table-driven implementations."""
    saved = list(sys.path)  # mutate._load puts each temp dir on sys.path; do not leak them
    try:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            base_py = d / "base_impl.py"
            base_py.write_text(f"TABLE = {dict(base)!r}\n\ndef f(x):\n    return TABLE.get(x, 0)\n")
            (d / "harness.py").write_text(f"def probe_inputs():\n    return [('f', (x,)) for x in {list(probes)!r}]\n")
            results = []
            for i, (mid, table) in enumerate(sorted(mutants.items())):
                mp = d / f"mut{i}__m1.py"
                mp.write_text(f"TABLE = {dict(table)!r}\n\ndef apply(base):\n"
                              f"    return {{'f': lambda x: TABLE.get(x, 0)}}\n")
                m = _mutate.Mutant(mid, "K-0.1", "table", "", str(mp))
                eq = _mutate.is_equivalent(str(base_py), _mutate.write_shim(str(base_py), m, d), d)
                results.append(_mutate.MutantResult(mid, "K-0.1", "impl", eq,
                                                    {"intent": ["test_kill"] if mid in killed else []}))
            cov = _mutate.coverage(results, ["intent"])
    finally:
        sys.path[:] = saved
    s = cov["suites"]["intent"]
    return {"equivalent": sorted(r.mutant_id for r in results if r.equivalent), "live": cov["mutants_live"],
            "killed": s["killed"], "coverage_pct": s["coverage_pct"],
            "survivors": sorted(x.rsplit("@", 1)[0] for x in s["survivors"])}


class _ScriptedLLM:
    """Stands in for the coding model: round n returns candidate n."""
    name = "scripted:fake"

    def complete(self, prompt, system="", temperature=0.0, tag=""):
        return f"```python\nCANDIDATE = {tag.rsplit('-r', 1)[-1]!r}\n```"


class _ScriptedRunner:
    """Stands in for pytest: returns the statuses the caller scripted for the original and each round."""
    name = "scripted"

    def __init__(self, before: dict[str, str], rounds: list[dict[str, str]]):
        self.before, self.rounds = before, rounds

    def run(self, test_files, adapter, harness_dir, target):
        m = re.search(r":repair-r(\d+)$", target)
        statuses = self.rounds[int(m.group(1)) - 1] if m else self.before
        results = []
        for name, status in statuses.items():
            slug, v = parse_test_name(name)
            results.append(_TestResult(f"properties/{_file_of(name)}::{name}", slug, v, status,
                                       counterexample=f"{name}(x=0)" if status != "passed" else None))
        return _RunResult(target, adapter, results, runner=self.name)


def _file_of(name: str) -> str:
    slug, v = parse_test_name(name)
    return f"test_{slug}__v{v}.py" if slug is not None else "test_other.py"


def repair(clause_id: str, before: dict[str, str], rounds: list[dict[str, str]]) -> dict:
    """kaizentic.repair.repair_clause with a scripted model and runner (one round per entry in `rounds`)."""
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        impl_file = d / "impl_under_repair.py"
        impl_file.write_text("ORIGINAL = True\n")
        names = set(before) | {n for r in rounds for n in r}
        files = sorted({d / "properties" / _file_of(n) for n in names})
        for f in files:
            f.parent.mkdir(exist_ok=True)
            f.write_text("# scripted property\n")
        r = _repair.repair_clause(_Clause(clause_id, "the clause under repair"), str(impl_file),
                                  [str(f) for f in files], str(d), _ScriptedRunner(before, rounds),
                                  _ScriptedLLM(), "impl", max_rounds=len(rounds), out_dir=d / ".kaizentic")
        replaced = impl_file.read_text() != "ORIGINAL = True\n"
    return {"fixed": r.fixed,
            "rounds": [{"round": a.round, "accepted": a.accepted, "clause_fixed": a.clause_fixed,
                        "regressions": list(a.regressions)} for a in r.attempts],
            "accepted_round": next((a.round for a in r.attempts if a.accepted), None),
            "implementation_replaced": replaced}

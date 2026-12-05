"""Offline tests for the dogfood project (Kaizentic checks Kaizentic): adapter, harness, generated properties."""
import importlib.util
import sys
from pathlib import Path

from kaizentic import ambiguity, formalize, split
from kaizentic.runner import LocalRunner, run_many

DOG = Path(__file__).resolve().parent.parent / "dogfood"
ADAPTER = DOG / "adapters" / "kaizentic_self.py"


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


impl = _load(ADAPTER, "dogfood_impl")
harness = _load(DOG / "harness.py", "dogfood_harness")


def test_repair_rejects_a_regressing_candidate():
    before = {"test_K_1_1__v1__a": "failed", "test_S_2__v1__b": "passed"}
    regress = {"test_K_1_1__v1__a": "passed", "test_S_2__v1__b": "failed"}
    clean = {"test_K_1_1__v1__a": "passed", "test_S_2__v1__b": "passed"}
    r = impl.repair("K-1.1", before, [regress])
    assert r["rounds"][0]["regressions"] == ["test_S_2__v1__b"] and not r["implementation_replaced"]
    r = impl.repair("K-1.1", before, [regress, clean])
    assert r["accepted_round"] == 2 and r["implementation_replaced"] and r["fixed"]


def test_intent_coverage_drops_equivalent_mutants():
    saved = list(sys.path)
    cov = impl.intent_coverage({1: 2}, {"m1": {1: 2}, "m2": {1: 3}, "m3": {5: 1}}, [1, 2], ["m1", "m2"])
    assert cov == {"equivalent": ["m1"], "live": 2, "killed": 1, "coverage_pct": 50.0, "survivors": ["m3"]}
    assert sys.path == saved  # temp dirs do not leak onto sys.path


def test_verdict_ignores_properties_the_reference_rejects():
    v = impl.verdict({1: "failed", 2: "passed"}, {1: "failed", 2: "passed"})
    assert v["suspects"] == [1] and v["verdict"] == "holds" and v["overall"] == "disputed"
    assert impl.verdict({1: "failed", 2: "failed"})["overall"] == "violated"


def test_harness_probes_are_deterministic_and_spec_splits_into_seven_clauses():
    calls = harness.probe_inputs(n=5)
    assert {fn for fn, _ in calls} <= set(impl.__all__)
    assert [getattr(impl, fn)(*a) for fn, a in calls] == [getattr(impl, fn)(*a) for fn, a in calls]
    clauses = split.split_rules((DOG / "SPEC.md").read_text(), prefix="K")
    assert [c.id for c in clauses] == [f"K-{i}.1" for i in range(1, 8)]
    assert "strategy" in formalize.describe_harness(DOG)


def test_dogfood_properties_hold_on_kaizentic():
    decisions = DOG / ".kaizentic" / "decisions.json"     # K-4.1 was decided by a human in Andon
    props = ambiguity.apply_decisions(formalize.collect_property_files(DOG / "properties_llm"), decisions)
    assert len(props) == 19
    runs = run_many(LocalRunner(max_examples=15), props, {"kaizentic": str(ADAPTER)}, str(DOG))
    clauses = split.split_rules((DOG / "SPEC.md").read_text(), prefix="K")
    verdicts = {v.clause_id: v.overall for v in ambiguity.analyze(clauses, runs, None,
                                                                   ambiguity.decided_slugs(decisions))}
    assert verdicts == {c.id: "holds" for c in clauses}

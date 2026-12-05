"""Offline tests: the LLM paths are exercised with a fake model."""
import json
from pathlib import Path

from kaizentic import ambiguity, formalize, mutate, split
from kaizentic.runner import LocalRunner, run_many
from kaizentic.schema import Clause, parse_test_name

EX = Path(__file__).resolve().parent.parent / "examples" / "semver"


class FakeLLM:
    name = "fake:test"

    def __init__(self, responses):
        self.responses = responses

    def complete(self, prompt, system="", temperature=0.0, tag=""):
        for key, text in self.responses.items():
            if key.startswith("@"):
                if key[1:] == tag:
                    return text
            elif key != "*" and key in prompt:
                return text
        return self.responses["*"]


def test_parse_test_name():
    assert parse_test_name("test_S_11_4__v2__numeric[x]") == ("S_11_4", 2)
    assert parse_test_name("test_other") == (None, None)


def test_split_rules_semver():
    cs = split.split_rules((EX / "spec_paraphrase.md").read_text())
    ids = [c.id for c in cs]
    assert "S-11.6" in ids and "S-2.2" in ids
    assert next(c for c in cs if c.id == "S-2.2").kind == "prohibition"


def test_split_rules_japanese():
    cs = split.split_rules("1. 建築物の高さは十メートルを超えてはならない。\n2. 申請者は図面を提出しなければならない。")
    assert [c.kind for c in cs] == ["prohibition", "requirement"]


def test_split_llm():
    llm = FakeLLM({"*": '```json\n[{"id": "S-1.1", "text": "x MUST be y", "kind": "requirement", "testable": true}]\n```'})
    assert split.split_llm("whatever", llm)[0].id == "S-1.1"


def test_formalize_and_run(tmp_path):
    clause = Clause("S-11.2", "When major, minor and patch are equal, a pre-release version MUST have lower precedence than a normal version.")
    code = '''```python
import impl
from hypothesis import given, strategies as st
from harness import cores, prerelease_ids, version_str

@given(cores, st.lists(prerelease_ids, min_size=1, max_size=2))
def test_S_11_2__v{v}__pre_lower(c, pre):
    assert impl.compare(version_str(*c, pre), version_str(*c)) == -1, "S-11.2"
```'''
    llm = FakeLLM({"Angle for this variant: Write the most direct": code.replace("{v}", "1"),
                   "edge cases": code.replace("{v}", "2"), "*": code.replace("{v}", "3")})
    files = formalize.formalize_all([clause], llm, EX, tmp_path, variants=3)
    assert len(files) == 3
    runs = run_many(LocalRunner(max_examples=30), [f.path for f in files],
                    {"semver_py": str(EX / "adapters/semver_py.py")}, str(EX))
    v = ambiguity.analyze([clause], runs)[0]
    assert v.per_target["semver_py"] == "holds"


def test_formalize_rejects_bad_names(tmp_path):
    clause = Clause("S-1.1", "x MUST be y")
    llm = FakeLLM({"*": "```python\ndef test_wrong_name():\n    assert True\n```"})
    assert formalize.formalize_all([clause], llm, EX, tmp_path, variants=1) == []


def test_text_mutants():
    c = Clause("S-10.4", "Build metadata MUST be ignored when determining version precedence.")
    ops = dict(mutate.text_mutants(c, 5))
    assert ops["negate"].startswith("Build metadata MUST NOT")
    assert "considered" in ops["ignored-considered"]


def test_generated_mutant_is_live(tmp_path):
    c = Clause("S-10.4", "Build metadata MUST be ignored when determining version precedence.")
    code = '''```python
def apply(base):
    def compare(a, b):
        r = base.compare(a, b)
        if r == 0 and a != b:
            return (a > b) - (a < b)
        return r
    return {"compare": compare}
```'''
    ms = mutate.generate_mutants([c], FakeLLM({"*": code}), "api", tmp_path, per_clause=1)
    shim = mutate.write_shim(str(EX / "adapters/semver_py.py"), ms[0], tmp_path)
    assert not mutate.is_equivalent(str(EX / "adapters/semver_py.py"), shim, EX)


CITY = Path(__file__).resolve().parent.parent / "examples" / "cityhall"

FIXED_A6 = '''```python
import math

COVERAGE = {"R1": 0.50, "R2": 0.60, "C": 0.80}
FAR = {"R1": 1.00, "R2": 2.00, "C": 4.00}
HEIGHT = {"R1": 10.0, "R2": 20.0}


def _coverage_limit(app):
    limit = COVERAGE[app["zone"]]
    if app["corner_lot"]:
        limit *= 1.10
    return limit


def _far_limit(app):
    limit = FAR[app["zone"]]
    if app["road_width_m"] < 12:
        limit = min(limit, app["road_width_m"] * 0.4)
    return limit


def review(app):
    v = []
    lot = app["lot_area_m2"]
    if app["footprint_m2"] / lot > _coverage_limit(app):
        v.append("A-2")
    if app["floor_area_m2"] / lot > FAR[app["zone"]]:
        v.append("A-4")
    if app["floor_area_m2"] / lot > _far_limit(app):
        v.append("A-5")
    if app["zone"] in HEIGHT and app["height_m"] > HEIGHT[app["zone"]]:
        v.append("A-6")
    if app["zone"] == "R1" and min(app["setback_front_m"], app["setback_side_m"]) < 1.0:
        v.append("A-7")
    if app["use"] == "apartment" and app["dwelling_units"] > 10:
        if app["parking_spaces"] < app["dwelling_units"] // 3:
            v.append("A-8")
    return {"approved": not v, "violations": v}
```'''


def test_repair_accepts_fix_and_rejects_regression(tmp_path):
    from kaizentic import repair
    import shutil
    impl = tmp_path / "checker.py"
    shutil.copy(CITY / "checker.py", impl)
    props = sorted(str(p) for p in (CITY / "properties").glob("test_A_*.py"))
    clause = Clause("A-6.1", "The building height MUST NOT exceed 10 m in R1 and 20 m in R2.")
    broken = FIXED_A6.replace('v.append("A-2")', 'pass')   # fixes A-6 but breaks A-2
    llm = FakeLLM({"@repair-r1": broken, "*": FIXED_A6})
    r = repair.repair_clause(clause, str(impl), props, str(CITY), LocalRunner(max_examples=100), llm,
                             "checker", max_rounds=3, out_dir=tmp_path)
    assert r.fixed and len(r.attempts) == 2
    assert r.attempts[0].regressions and not r.attempts[0].accepted
    assert '> HEIGHT[app["zone"]]' in impl.read_text() and "+    if app" in r.diff


def test_suspect_clause_stops_the_line_only_when_wrong_under_every_reading():
    from kaizentic.schema import RunResult, TestResult
    c = Clause("A-3.1", "On a corner lot, the coverage limit MUST be increased by 10%.")
    def run(target, statuses):
        return RunResult(target, "x.py", [TestResult(f"p::test_A_3_1__v{v}__x", "A_3_1", v, st, "ce" if st == "failed" else None)
                                          for v, st in statuses.items()])
    suspects = {"A_3_1": {2: "fails on the reference"}}
    other_reading = ambiguity.analyze([c], {"t": run("t", {1: "failed", 2: "passed"})}, suspects)[0]
    assert other_reading.overall == "disputed"                    # follows v2's reading: ask a human
    wrong_everywhere = ambiguity.analyze([c], {"t": run("t", {1: "failed", 2: "failed"})}, suspects)[0]
    assert wrong_everywhere.overall == "violated"                 # no reading makes it right: stop the line
    assert ambiguity.inbox([wrong_everywhere], "nowhere")         # and the question still goes to Andon


def test_apply_decisions_ignores_files_without_variant(tmp_path):
    d = tmp_path / "decisions.json"
    d.write_text('{"A-3.1": {"keep_variant": 1, "note": "x"}}')
    files = ["p/test_A_3_1__v1.py", "p/test_A_3_1__v2.py", "p/test_helpers.py"]
    assert ambiguity.apply_decisions(files, d) == ["p/test_A_3_1__v1.py", "p/test_helpers.py"]


def test_replay_keeps_each_models_recording_apart(tmp_path):
    """Green but Wrong asks several models the same prompt: replay must not hand haiku opus's answer."""
    from kaizentic.llm import LLM
    for i, m in enumerate(["claude-haiku-5-5", "claude-opus-5-5"]):
        (tmp_path / f"{i}.json").write_text(json.dumps({"provider": "claude-code", "model": m, "system": "s",
                                                        "prompt": "p", "temperature": 1.0, "tag": "run1",
                                                        "text": f"answer from {m}"}))
    for m in ["claude-haiku-5-5", "claude-opus-5-5"]:
        assert LLM(provider="replay", model=m, cache_dir=tmp_path).complete("p", "s", 1.0, "run1") == f"answer from {m}"
    # a model that never recorded it still replays someone's recording (formalize demos record with one model)
    assert LLM(provider="replay", model="other", cache_dir=tmp_path).complete("p", "s", 1.0, "run1").startswith("answer")

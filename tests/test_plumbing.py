"""Offline tests: the LLM paths are exercised with a fake model."""
import json
from pathlib import Path

from intentci import ambiguity, formalize, mutate, split
from intentci.runner import LocalRunner, run_many
from intentci.schema import Clause, parse_test_name

EX = Path(__file__).resolve().parent.parent / "examples" / "semver"


class FakeLLM:
    name = "fake:test"

    def __init__(self, responses):
        self.responses = responses

    def complete(self, prompt, system="", temperature=0.0, tag=""):
        for key, text in self.responses.items():
            if key in prompt and (not key.startswith("@") or key[1:] == tag):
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

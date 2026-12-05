"""Shared Hypothesis strategies + helpers for properties about Kaizentic itself."""
from __future__ import annotations

import random

from hypothesis import strategies as st

__all__ = ["clause_ids", "variants", "test_texts", "statuses", "variant_statuses", "must_sentences",
           "other_sentences", "numbered_spec", "property_file", "tables", "probe_sets", "mutant_ids"]

_PREFIXES = ["K", "S", "A", "RFC"]
_STATUSES = ["passed", "failed", "error", "skipped"]
_SUBJECTS = ["The parser", "Every report", "A clause", "The runner", "Each variant", "The badge", "An adapter",
             "The cache"]
_VERBS = ["keep the order", "write one file", "stop the line", "count the mutant", "accept the input",
          "change the result", "reuse a recorded answer", "print the counterexample"]
_TAILS = ["", " when the input is empty", " for version 1.0.0", " within 3 seconds", " (see section 4)",
          " for every target"]
_PLAIN = ["This section is informative.", "The parser reads Markdown.", "Examples follow below.",
          "Reports are written as JSON.", "A badge shows the coverage.", "Each clause has an id."]


def _slug(clause_id: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in clause_id)


def _clause_id(prefix: str, n: int, k: int) -> str:
    return f"{prefix}-{n}" + (f".{k}" if k else "")


#: a clause id as Kaizentic writes them, e.g. "K-3.1", "S-11", "A-2.14", "RFC-7.2"
clause_ids = st.builds(_clause_id, st.sampled_from(_PREFIXES), st.integers(1, 40), st.integers(0, 12))

#: a variant number, 1 to 120 (`kaizentic formalize --variants N` does not cap N, so 10+ is valid)
variants = st.integers(1, 120)

#: the free-text tail of a test name: lowercase snake_case, e.g. "keeps_order"
test_texts = st.from_regex(r"[a-z][a-z0-9]{0,8}(_[a-z0-9]{1,8}){0,3}", fullmatch=True)

#: one property status: "passed", "failed", "error" or "skipped"
statuses = st.sampled_from(_STATUSES)

#: {variant number: status} for the 1 to 3 variants of one clause, e.g. {1: "passed", 2: "failed"}
variant_statuses = st.dictionaries(st.integers(1, 3), statuses, min_size=1, max_size=3)

#: one English sentence containing MUST or MUST NOT, capitalised, ending with "."
must_sentences = st.builds(lambda s, k, v, t: f"{s} {k} {v}{t}.", st.sampled_from(_SUBJECTS),
                           st.sampled_from(["MUST", "MUST NOT"]), st.sampled_from(_VERBS), st.sampled_from(_TAILS))

#: one English sentence with no requirement keyword at all (not a clause), capitalised, ending with "."
other_sentences = st.sampled_from(_PLAIN)

#: a behaviour table {input: output} over small ints; the function it describes returns table.get(x, 0)
tables = st.dictionaries(st.integers(0, 20), st.integers(-3, 3), max_size=8)

#: a list of distinct probe inputs (small ints, 0 to 20)
probe_sets = st.lists(st.integers(0, 20), unique=True, max_size=10)

#: a mutant id, "m1" to "m9"
mutant_ids = st.integers(1, 9).map(lambda i: f"m{i}")


def numbered_spec(items: list[list[str]]) -> str:
    """Markdown spec with one numbered item per list of sentences: numbered_spec([["A MUST b."], ["C is d."]])."""
    lines = ["# Spec", ""] + [f"{i}. {' '.join(sentences)}" for i, sentences in enumerate(items, start=1)]
    return "\n".join(lines) + "\n"


def property_file(clause_id: str, variant: int) -> str:
    """Path of a clause variant's property file: property_file("K-6.1", 2) -> "properties/test_K_6_1__v2.py"."""
    return f"properties/test_{_slug(clause_id)}__v{variant}.py"


def probe_inputs(n: int = 40, seed: int = 0) -> list[tuple[str, tuple]]:
    """Deterministic calls on every adapter function (for mutant equivalence)."""
    rng = random.Random(seed)
    calls: list[tuple[str, tuple]] = []

    def cid() -> str:
        return _clause_id(rng.choice(_PREFIXES), rng.randint(1, 40), rng.randint(0, 12))

    def tname(c: str, v: int) -> str:
        return f"test_{_slug(c)}__v{v}__{rng.choice(['p', 'keeps_order', 'x1', 'edge_case'])}"

    for _ in range(n):
        c, v = cid(), rng.choice([rng.randint(1, 9), rng.randint(10, 120)])
        calls.append(("clause_slug", (c,)))
        calls.append(("parse_test_name", (tname(c, v),)))
        calls.append(("parse_test_name", (rng.choice(["test_other", "helper", f"test_{_slug(c)}"]),)))

        items = [[rng.choice(_PLAIN) if rng.random() < 0.3 else
                  f"{rng.choice(_SUBJECTS)} {rng.choice(['MUST', 'MUST NOT'])} {rng.choice(_VERBS)}"
                  f"{rng.choice(_TAILS)}." for _ in range(rng.randint(1, 3))] for _ in range(rng.randint(1, 4))]
        calls.append(("split_spec", (numbered_spec(items),)))

        cids = list({cid() for _ in range(3)})
        files = [property_file(x, k) for x in cids for k in range(1, rng.randint(2, 4))]
        decisions = {x: rng.randint(1, 3) for x in cids if rng.random() < 0.6}
        calls.append(("apply_decisions", (files, decisions)))

        target = {k: rng.choice(_STATUSES) for k in range(1, rng.randint(2, 4))}
        reference = None if rng.random() < 0.3 else {k: rng.choice(["passed", "passed", "failed"]) for k in target}
        calls.append(("verdict", (target, reference)))

        base = {x: rng.randint(-3, 3) for x in rng.sample(range(21), rng.randint(0, 6))}
        muts = {f"m{j}": ({**base, rng.randint(0, 20): rng.randint(-3, 3)} if rng.random() < 0.7 else dict(base))
                for j in range(1, rng.randint(2, 5))}
        probes = rng.sample(range(21), rng.randint(0, 12))
        killed = [m for m in muts if rng.random() < 0.5]
        calls.append(("intent_coverage", (base, muts, probes, killed)))

        c = cid()
        names = [tname(c, k) for k in (1, 2, 3)] + [tname(cid(), 1) for _ in range(2)]
        before = {nm: rng.choice(["passed", "passed", "failed", "error"]) for nm in names}
        rounds = [{nm: rng.choice(["passed", "passed", "failed"]) for nm in names}
                  for _ in range(rng.randint(0, 3))]
        calls.append(("repair", (c, before, rounds)))
    return calls

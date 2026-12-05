"""Spec mutation testing -> intent coverage.

1. Mutate a clause's text (rule operators, or an LLM) -> "mutated clause".
2. Turn the mutated clause into a *behavioural mutant*: a small override module
   `apply(base) -> {fn_name: fn}` that makes the implementation follow the
   mutated clause instead of the real one (LLM-written, or hand-written seeds).
3. Drop equivalent mutants (identical behaviour on probe inputs).
4. Run each test suite on every mutant. A mutant is *killed* by a suite when some
   test passes on the original implementation and fails on the mutant.

intent coverage = killed / non-equivalent mutants, per clause and overall.
"""
from __future__ import annotations

import importlib.util
import re
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .llm import LLM, extract_block
from .runner import Runner
from .schema import Clause, RunResult

# ------------------------------------------------------------------ text operators
TEXT_OPERATORS: list[tuple[str, str, str]] = [
    ("negate", r"\bMUST NOT\b", "MUST"),
    ("negate", r"\bMUST\b(?! NOT)", "MUST NOT"),
    ("flip-order", r"\blower\b", "higher"),
    ("flip-order", r"\bhigher\b", "lower"),
    ("flip-length", r"\blonger\b", "shorter"),
    ("numeric-lexical", r"\bnumerically\b", "lexically"),
    ("lexical-numeric", r"\blexically\b", "numerically"),
    ("ignored-considered", r"\bignored\b", "considered"),
    ("reset-kept", r"\breset to 0\b", "kept unchanged"),
    ("weaken", r"\bMUST\b", "MAY"),
]


def text_mutants(clause: Clause, limit: int = 3) -> list[tuple[str, str]]:
    """Return [(operator, mutated_text)] for a clause, most meaningful first."""
    out, seen = [], set()
    for op, pat, rep in TEXT_OPERATORS:
        if re.search(pat, clause.text):
            m = re.sub(pat, rep, clause.text, count=1)
            if m not in seen and m != clause.text:
                seen.add(m)
                out.append((op, m))
        if len(out) >= limit:
            break
    return out


# ------------------------------------------------------------------ behavioural mutants
MUTANT_SYSTEM = "You write minimal behavioural mutants of an implementation for mutation testing. Output one python code block only."

MUTANT_PROMPT = """Original clause {id}: \"\"\"{original}\"\"\"
Mutated clause:    \"\"\"{mutated}\"\"\"

API of the implementation:
{api}

Write a python module that defines:

    def apply(base):
        ...
        return {{"<function name>": <function>, ...}}

`base` is the real implementation module. Return replacements ONLY for the functions
that must change so the implementation follows the MUTATED clause instead of the
original one. Every other behaviour must stay exactly as in `base` (call base.* for it).
Keep it small and deterministic. Standard library only."""


@dataclass
class Mutant:
    id: str              # "S-10.4/m1"
    clause_id: str
    operator: str
    mutated_text: str
    path: str            # module with apply(base)
    provider: str = "fixture"


def generate_mutants(clauses: list[Clause], llm: LLM, api_md: str, out_dir: str | Path,
                     per_clause: int = 2) -> list[Mutant]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    mutants = []
    for c in clauses:
        if not c.testable:
            continue
        for k, (op, mtext) in enumerate(text_mutants(c, per_clause), start=1):
            code = extract_block(llm.complete(
                MUTANT_PROMPT.format(id=c.id, original=c.text, mutated=mtext, api=api_md),
                system=MUTANT_SYSTEM, tag=f"m{k}"), "python")
            path = out / f"{c.slug}__m{k}.py"
            path.write_text(f'MUTANT = {{"clause_id": "{c.id}", "operator": "{op}", '
                            f'"mutated_text": {mtext!r}}}\n\n{code}\n')
            mutants.append(Mutant(f"{c.id}/m{k}", c.id, op, mtext, str(path), llm.name))
    return mutants


def load_mutants(mut_dir: str | Path) -> list[Mutant]:
    out = []
    for p in sorted(Path(mut_dir).glob("*__m*.py")):
        mod = _load(p, f"mutmeta_{p.stem}")
        meta = getattr(mod, "MUTANT", {})
        cid = meta.get("clause_id", p.stem.split("__m")[0])
        k = p.stem.rsplit("__m", 1)[1]
        out.append(Mutant(f"{cid}/m{k}", cid, meta.get("operator", "?"), meta.get("mutated_text", ""),
                          str(p), meta.get("provider", "fixture")))
    return out


def _load(path: str | Path, name: str):
    path = Path(path)
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SHIM = '''\
# Auto-generated adapter: {base} with mutant {mutant} applied.
import importlib.util as _u, sys as _sys
_sys.path.insert(0, {mutdir!r})
def _load(p, n):
    s = _u.spec_from_file_location(n, p); m = _u.module_from_spec(s); s.loader.exec_module(m); return m
_base = _load({base!r}, "kaizentic_base_impl")
_mut = _load({mutant!r}, "kaizentic_mutant")
for _k in dir(_base):
    if not _k.startswith("_"):
        globals()[_k] = getattr(_base, _k)
globals().update(_mut.apply(_base))
'''


def write_shim(base_adapter: str, mutant: Mutant, tmpdir: str | Path) -> str:
    p = Path(tmpdir) / f"shim_{Path(base_adapter).stem}_{Path(mutant.path).stem}.py"
    p.write_text(SHIM.format(base=str(Path(base_adapter).resolve()), mutant=str(Path(mutant.path).resolve()),
                             mutdir=str(Path(mutant.path).resolve().parent)))
    return str(p)


def _outcome(mod, fn: str, args: tuple):
    try:
        return ("ok", getattr(mod, fn)(*args))
    except Exception as e:  # noqa: BLE001 — behaviour comparison only
        return ("err", type(e).__name__)


def is_equivalent(base_adapter: str, shim: str, harness_dir: str | Path) -> bool:
    harness = _load(Path(harness_dir) / "harness.py", "kaizentic_harness_probe")
    probe = getattr(harness, "probe_inputs", None)
    if probe is None:
        return False
    base = _load(base_adapter, f"eq_base_{Path(base_adapter).stem}")
    mut = _load(shim, f"eq_{Path(shim).stem}")
    return all(_outcome(base, fn, a) == _outcome(mut, fn, a) for fn, a in probe())


# ------------------------------------------------------------------ coverage
@dataclass
class MutantResult:
    mutant_id: str
    clause_id: str
    target: str
    equivalent: bool
    killed_by: dict[str, list[str]] = field(default_factory=dict)   # suite -> killing test ids


def _passed(run: RunResult) -> set[str]:
    return {r.test_id.split("::")[-1] for r in run.results if r.status == "passed"}


def _broken(run: RunResult) -> set[str]:
    return {r.test_id.split("::")[-1] for r in run.results if r.status in ("failed", "error")}


def run_mutation(runner: Runner, mutants: list[Mutant], adapters: dict[str, str],
                 suites: dict[str, list[str]], harness_dir: str, workers: int = 4) -> list[MutantResult]:
    from concurrent.futures import ThreadPoolExecutor

    baselines = {(t, s): runner.run(files, a, harness_dir, t)
                 for t, a in adapters.items() for s, files in suites.items() if files}
    results: list[MutantResult] = []
    with tempfile.TemporaryDirectory() as tmp:
        jobs = []
        for t, a in adapters.items():
            for m in mutants:
                shim = write_shim(a, m, tmp)
                mr = MutantResult(m.id, m.clause_id, t, is_equivalent(a, shim, harness_dir))
                results.append(mr)
                if not mr.equivalent:
                    jobs.append((mr, t, shim))

        def work(job):
            mr, t, shim = job
            for s, files in suites.items():
                if not files:
                    continue
                run = runner.run(files, shim, harness_dir, f"{t}:{mr.mutant_id}")
                mr.killed_by[s] = sorted(_passed(baselines[(t, s)]) & _broken(run))

        with ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(work, jobs))
    return results


def coverage(results: list[MutantResult], suites: list[str]) -> dict:
    """Intent coverage per suite: overall and per clause, over non-equivalent mutants."""
    live = [r for r in results if not r.equivalent]
    out = {"mutants_total": len(results), "mutants_equivalent": len(results) - len(live),
           "mutants_live": len(live), "suites": {}}
    for s in suites:
        killed = [r for r in live if r.killed_by.get(s)]
        per_clause: dict[str, list[int]] = {}
        for r in live:
            k, n = per_clause.get(r.clause_id, [0, 0])
            per_clause[r.clause_id] = [k + (1 if r.killed_by.get(s) else 0), n + 1]
        out["suites"][s] = {
            "killed": len(killed),
            "coverage_pct": round(100 * len(killed) / len(live), 1) if live else None,
            "per_clause": {c: {"killed": k, "live": n} for c, (k, n) in per_clause.items()},
            "survivors": [r.mutant_id + "@" + r.target for r in live if not r.killed_by.get(s)],
        }
    return out


def results_json(results: list[MutantResult]) -> list[dict]:
    return [asdict(r) for r in results]

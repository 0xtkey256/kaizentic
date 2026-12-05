"""Counterexample-guided repair loop.

For each violated clause:
  1. give the coding model the clause, any human clarifications, the failing
     property, the counterexample and the implementation source;
  2. run *all* properties on the candidate it returns;
  3. accept only if the clause now holds AND nothing that passed before fails
     (no regressions); otherwise feed the new failures back and try again.

Accepted fixes overwrite the implementation file (a backup and a diff are kept).
"""
from __future__ import annotations

import difflib
import shutil
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .llm import LLM, extract_block
from .runner import Runner
from .schema import Clause, RunResult, clause_slug

REPAIR_SYSTEM = ("You fix implementations so they satisfy a specification clause. Change as little as possible. "
                 "Output the complete corrected file in one python code block.")

REPAIR_PROMPT = """Spec clause {id}:
\"\"\"{text}\"\"\"
{clarifications}
The implementation below violates this clause. A property test found this counterexample:
{counterexamples}

Failing property test:
```python
{test_source}
```

Implementation ({filename}):
```python
{source}
```
{feedback}
Return the complete corrected {filename}. Keep the public API and all other behaviour unchanged."""


@dataclass
class RepairAttempt:
    round: int
    accepted: bool
    clause_fixed: bool
    regressions: list[str] = field(default_factory=list)
    still_failing: list[str] = field(default_factory=list)


@dataclass
class RepairResult:
    clause_id: str
    target: str
    fixed: bool
    attempts: list[RepairAttempt] = field(default_factory=list)
    diff: str = ""


def _names(run: RunResult, statuses: tuple[str, ...]) -> set[str]:
    return {r.test_id.split("::")[-1] for r in run.results if r.status in statuses}


def _clause_tests(run: RunResult, slug: str) -> list:
    return [r for r in run.results if r.clause_id == slug]


def repair_clause(clause: Clause, impl_path: str, prop_files: list[str], harness_dir: str,
                  runner: Runner, llm: LLM, target: str, clarifications: str = "",
                  max_rounds: int = 3, out_dir: str | Path = ".kaizentic") -> RepairResult:
    impl = Path(impl_path)
    original = impl.read_text()
    slug = clause_slug(clause.id)
    before = runner.run(prop_files, str(impl), harness_dir, target)
    passed_before = _names(before, ("passed",))
    failing = [r for r in _clause_tests(before, slug) if r.status == "failed"]
    result = RepairResult(clause.id, target, fixed=False)
    if not failing:
        result.fixed = True
        return result

    clause_files = [f for f in prop_files if Path(f).name.startswith(f"test_{slug}__v")]
    failing_files = {r.test_id.split("::")[0].split("/")[-1] for r in failing}
    test_source = "\n\n".join(Path(f).read_text() for f in clause_files if Path(f).name in failing_files)
    ces = "\n".join(f"- {r.counterexample or r.test_id}: {r.message or ''}" for r in failing)
    feedback = ""
    source = original

    with tempfile.TemporaryDirectory() as tmp:
        for rnd in range(1, max_rounds + 1):
            prompt = REPAIR_PROMPT.format(
                id=clause.id, text=clause.text,
                clarifications=f"\nHuman clarifications of the spec:\n{clarifications}\n" if clarifications else "",
                counterexamples=ces, test_source=test_source, filename=impl.name, source=source,
                feedback=feedback)
            candidate = extract_block(llm.complete(prompt, system=REPAIR_SYSTEM, tag=f"repair-r{rnd}"), "python")
            cand_path = Path(tmp) / f"r{rnd}_{impl.name}"
            cand_path.write_text(candidate + "\n")
            after = runner.run(prop_files, str(cand_path), harness_dir, f"{target}:repair-r{rnd}")
            ct = _clause_tests(after, slug)
            clause_fixed = bool(ct) and all(r.status == "passed" for r in ct)
            regressions = sorted(passed_before & _names(after, ("failed", "error")))
            still = [f"{r.counterexample or r.test_id}: {r.message or ''}" for r in ct if r.status != "passed"]
            accepted = clause_fixed and not regressions
            result.attempts.append(RepairAttempt(rnd, accepted, clause_fixed, regressions, still))
            if accepted:
                backup = Path(out_dir) / "backup" / f"{impl.stem}.{int(time.time())}{impl.suffix}"
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(impl, backup)
                new = cand_path.read_text()
                impl.write_text(new)
                result.fixed = True
                result.diff = "".join(difflib.unified_diff(
                    original.splitlines(True), new.splitlines(True), f"a/{impl.name}", f"b/{impl.name}"))
                d = Path(out_dir) / "repairs" / f"{slug}.diff"
                d.parent.mkdir(parents=True, exist_ok=True)
                d.write_text(result.diff)
                break
            source = candidate
            feedback = "\nYour previous attempt was rejected.\n"
            if still:
                feedback += "The clause still fails:\n" + "\n".join(f"- {s}" for s in still) + "\n"
            if regressions:
                feedback += "It broke tests that passed before: " + ", ".join(regressions) + "\n"
    return result


def results_json(results: list[RepairResult]) -> list[dict]:
    return [asdict(r) for r in results]

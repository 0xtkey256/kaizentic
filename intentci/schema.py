"""Data contract shared by every Intent CI component.

All artifacts are plain JSON so the spec engine (Python), the sandbox runner
(Docker, Johnny) and the dashboard can be built and swapped independently.
See CONTRACT.md for the human-readable version.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

SCHEMA_VERSION = "0.1"

ClauseKind = Literal["requirement", "prohibition", "permission", "definition", "informative"]
Status = Literal["passed", "failed", "error", "skipped"]


@dataclass
class Clause:
    id: str                      # "S-11.4"  stable, used in test names as S_11_4
    text: str                    # the clause, as written in the spec
    source: str = ""             # file + location, e.g. "spec.md#11"
    kind: ClauseKind = "requirement"
    testable: bool = True        # False for definitions / prose with no behaviour

    @property
    def slug(self) -> str:
        return clause_slug(self.id)


@dataclass
class PropertyFile:
    """One generated pytest file. Test function names MUST follow
    test_<clause slug>__v<variant>__<free text>, e.g. test_S_11_4__v2__numeric_ids."""
    clause_id: str
    variant: int
    path: str
    provider: str = ""           # which model wrote it ("fixture" for hand-written seeds)


@dataclass
class TestResult:
    test_id: str                 # pytest node id
    clause_id: str | None
    variant: int | None
    status: Status
    counterexample: str | None = None   # Hypothesis "Falsifying example" line(s)
    message: str | None = None          # short failure message
    duration_s: float = 0.0


@dataclass
class RunResult:
    """What a runner returns for one (target, adapter) pair: results.json."""
    target: str                  # e.g. "semver_py"
    adapter: str                 # path of the adapter module that was tested
    results: list[TestResult] = field(default_factory=list)
    runner: str = "local"
    schema: str = SCHEMA_VERSION

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> "RunResult":
        return cls(
            target=d["target"],
            adapter=d["adapter"],
            results=[TestResult(**r) for r in d.get("results", [])],
            runner=d.get("runner", "local"),
            schema=d.get("schema", SCHEMA_VERSION),
        )


def clause_slug(clause_id: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in clause_id)


def parse_test_name(name: str) -> tuple[str | None, int | None]:
    """test_S_11_4__v2__numeric_ids -> ("S_11_4", 2)."""
    base = name.split("[")[0]
    if not base.startswith("test_") or "__v" not in base:
        return None, None
    head, rest = base[len("test_"):].split("__v", 1)
    num = ""
    for ch in rest:
        if ch.isdigit():
            num += ch
        else:
            break
    return head, int(num) if num else None


def save_json(path: str | Path, obj: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if hasattr(obj, "to_json"):
        obj = obj.to_json()
    elif isinstance(obj, list) and obj and hasattr(obj[0], "__dataclass_fields__"):
        obj = [asdict(o) for o in obj]
    elif hasattr(obj, "__dataclass_fields__"):
        obj = asdict(obj)
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def load_clauses(path: str | Path) -> list[Clause]:
    data = json.loads(Path(path).read_text())
    return [Clause(**c) for c in data["clauses"]]


def save_clauses(path: str | Path, clauses: list[Clause], spec: str = "") -> None:
    save_json(path, {"schema": SCHEMA_VERSION, "spec": spec, "clauses": [asdict(c) for c in clauses]})

"""Turn raw run results into clause verdicts + a human decision inbox.

Per (clause, target):
  holds      every variant passed
  violated   every variant that ran failed  -> implementation likely breaks the clause
  disputed   variants disagree               -> the clause is ambiguous (or a variant is wrong)
  broken     a variant errored (the property itself is invalid)
  untested   no variant ran

Across targets: if implementations get different verdicts on the same clause,
that is a differential finding worth showing.

Who checks the checker? When a reference implementation is configured, every
property first runs against it. A variant that fails on the reference is a
*suspect*: it is either wrong or reads the clause another way, so the clause goes
to Andon (a human decides) and the suspect never counts as evidence. A variant
the reference validated that fails on a target is a counterexample: violated,
even if a weaker variant missed it.
"""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .schema import Clause, RunResult, clause_slug


@dataclass
class ClauseVerdict:
    clause_id: str
    text: str
    per_target: dict[str, str] = field(default_factory=dict)          # target -> verdict
    variants: dict[str, dict[int, str]] = field(default_factory=dict)  # target -> {variant: status}
    counterexamples: dict[str, list[str]] = field(default_factory=dict)
    implementations_disagree: bool = False
    suspects: dict[int, str] = field(default_factory=dict)   # variant -> why it contradicts the reference
    decided: bool = False                                     # a human answered this clause in Andon

    @property
    def overall(self) -> str:
        if self.suspects and not self.decided:  # open question; stop the line only if wrong under every reading
            return "violated" if "violated" in self.per_target.values() else "disputed"
        vs = set(self.per_target.values())
        for v in ("broken", "disputed", "violated"):
            if v in vs:
                return v
        if vs == {"holds"}:
            return "holds"
        return "untested" if not vs or vs == {"untested"} else "holds"


def _verdict(statuses: dict[int, str], validated: bool = False) -> str:
    ran = {v: s for v, s in statuses.items() if s != "skipped"}
    if not ran:
        return "untested"
    if any(s == "error" for s in ran.values()):
        return "broken"
    vals = set(ran.values())
    if vals == {"passed"}:
        return "holds"
    if vals == {"failed"} or validated:
        return "violated"
    return "disputed"


def broken_on_reference(ref: RunResult) -> dict[str, str]:
    """{property file name: error} for properties that crash on the reference (invalid test code, not
    a reading of the clause): they are excluded and reported for regeneration, never sent to Andon."""
    out: dict[str, str] = {}
    for r in ref.results:
        if r.status == "error":
            out.setdefault(Path(r.test_id.split("::")[0]).name, (r.message or r.test_id)[:200])
    return out


def suspects_from_reference(ref: RunResult) -> dict[str, dict[int, str]]:
    """{clause slug: {variant: counterexample}} for every property that fails (asserts) on the reference."""
    out: dict[str, dict[int, str]] = defaultdict(dict)
    for r in ref.results:
        if r.clause_id and r.status == "failed":
            msg = (r.message or "").replace("AssertionError: ", "")
            out[r.clause_id].setdefault(r.variant or 1, (r.counterexample or r.test_id) + (f" — {msg}" if msg else ""))
    return dict(out)


def decided_slugs(decisions_path: str | Path) -> set[str]:
    p = Path(decisions_path)
    return {clause_slug(c) for c in json.loads(p.read_text())} if p.exists() else set()


def analyze(clauses: list[Clause], runs: dict[str, RunResult],
            suspects: dict[str, dict[int, str]] | None = None,
            decided: set[str] | None = None) -> list[ClauseVerdict]:
    """`suspects` comes from running the properties on a reference implementation (None: no reference)."""
    by_slug = {c.slug: c for c in clauses}
    validated = suspects is not None
    suspects = suspects or {}
    decided = decided or set()
    out: dict[str, ClauseVerdict] = {}
    for target, run in runs.items():
        grouped: dict[str, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))
        ces: dict[str, list[str]] = defaultdict(list)
        for r in run.results:
            if not r.clause_id:
                continue
            grouped[r.clause_id][r.variant or 1].append(r.status)
            if r.counterexample:
                msg = (r.message or "").replace("AssertionError: ", "")
                ces[r.clause_id].append(f"v{r.variant}: {r.counterexample}" + (f" — {msg}" if msg else ""))
        for slug, variants in grouped.items():
            clause = by_slug.get(slug)
            cid = clause.id if clause else slug
            cv = out.setdefault(cid, ClauseVerdict(cid, clause.text if clause else ""))
            ces[slug] = [c for c in ces[slug] if not any(c.startswith(f"v{v}:") for v in suspects.get(slug, {}))]
            # a variant with several test functions passes only if all of them pass
            vstat = {}
            for v, sts in variants.items():
                if "error" in sts:
                    vstat[v] = "error"
                elif "failed" in sts:
                    vstat[v] = "failed"
                elif all(s == "skipped" for s in sts):
                    vstat[v] = "skipped"
                else:
                    vstat[v] = "passed"
            cv.variants[target] = vstat
            cv.suspects = suspects.get(slug, {})
            cv.decided = slug in decided
            trusted = {v: st for v, st in vstat.items() if v not in cv.suspects}
            if cv.suspects and not cv.decided:
                # each suspect variant is another reading of the clause; the reference's reading is `trusted`
                ran = [st for st in trusted.values() if st != "skipped"]
                other_reading_holds = any(vstat.get(v) == "passed" for v in cv.suspects)
                if any(st == "failed" for st in ran) and not other_reading_holds:
                    # evidence from a reference-validated property, and no other reading rescues it
                    # (a suspect alone is never evidence: dogfood clause K-4.1)
                    cv.per_target[target] = "violated"
                elif ran and all(st == "passed" for st in ran):
                    cv.per_target[target] = "holds"
                else:
                    cv.per_target[target] = "disputed"      # holds under some reading: a human decides
            else:
                cv.per_target[target] = _verdict(trusted, validated) if trusted else "untested"
            if ces[slug]:
                cv.counterexamples[target] = ces[slug]
    for c in clauses:  # testable clauses with no property yet
        if c.testable and c.kind != "informative" and c.id not in out:
            out[c.id] = ClauseVerdict(c.id, c.text, per_target={t: "untested" for t in runs})
    for cv in out.values():
        cv.implementations_disagree = len(set(cv.per_target.values())) > 1
    order = {c.id: i for i, c in enumerate(clauses)}
    return sorted(out.values(), key=lambda v: order.get(v.clause_id, 1e9))


def inbox(verdicts: list[ClauseVerdict], prop_dir: str | Path) -> list[dict]:
    """Questions for a human: one per disputed or broken clause."""
    items = []
    for cv in verdicts:
        if cv.overall not in ("disputed", "broken") and not (cv.suspects and not cv.decided):
            continue
        readings = {}
        for f in sorted(Path(prop_dir).glob(f"test_{clause_slug(cv.clause_id)}__v*.py")):
            v = int(f.stem.rsplit("__v", 1)[1])
            head = f.read_text().splitlines()[:6]
            reading = [l.split(":", 1)[1].strip() for l in head if l.startswith("# Reading:")]
            comment = reading or [l[1:].strip() for l in head[1:4]
                                  if l.startswith("#") and not l.startswith("# Clause:")]
            readings[v] = {"file": str(f), "note": " ".join(comment)}
        if cv.suspects:
            agree = sorted(set(readings) - set(cv.suspects))
            sus = sorted(cv.suspects)
            question = (f"{cv.clause_id} can be read more than one way"
                        + (f": reading{'s' if len(agree) > 1 else ''} {', '.join(map(str, agree))} "
                           f"agree{'' if len(agree) > 1 else 's'} with the reference" if agree else "")
                        + f", reading{'s' if len(sus) > 1 else ''} {', '.join(map(str, sus))} "
                          f"do{'' if len(sus) > 1 else 'es'} not. Which one is meant?")
        elif cv.overall == "disputed":
            question = f"{cv.clause_id} can be read more than one way. Which reading is meant?"
        else:
            question = f"A property for {cv.clause_id} is invalid. Regenerate or fix it?"
        items.append({
            "clause_id": cv.clause_id,
            "clause": cv.text,
            "kind": cv.overall,
            "question": question,
            "reference_contradicts": cv.suspects,
            "variants_by_target": cv.variants,
            "counterexamples": cv.counterexamples,
            "readings": readings,
        })
    return items


def record_decision(decisions_path: str | Path, clause_id: str, keep_variant: int, note: str,
                    clarifications_md: str | Path | None = None) -> dict:
    """Store a human answer. The kept variant becomes the clause's regression property and
    the note is appended to the spec's clarifications, so the next run starts from it."""
    p = Path(decisions_path)
    data = json.loads(p.read_text()) if p.exists() else {}
    data[clause_id] = {"keep_variant": keep_variant, "note": note}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    if clarifications_md:
        c = Path(clarifications_md)
        prev = c.read_text() if c.exists() else "# Clarifications (decided by humans via Kaizentic)\n\n"
        c.write_text(prev + f"- **{clause_id}**: {note}\n")
    return data[clause_id]


def apply_decisions(prop_files: list[str], decisions_path: str | Path) -> list[str]:
    """Drop the variants a human rejected."""
    p = Path(decisions_path)
    if not p.exists():
        return prop_files
    dec = json.loads(p.read_text())
    keep = {clause_slug(cid): d["keep_variant"] for cid, d in dec.items()}
    out = []
    for f in prop_files:
        stem = Path(f).stem[len("test_"):]
        slug, _, v = stem.rpartition("__v")
        if slug and v.isdigit() and slug in keep and int(v) != keep[slug]:
            continue
        out.append(f)
    return out


def verdicts_json(verdicts: list[ClauseVerdict]) -> list[dict]:
    return [dict(asdict(v), overall=v.overall) for v in verdicts]

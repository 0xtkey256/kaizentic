"""Spec -> atomic clauses.

Two splitters:
  * rules  : deterministic, offline. Works on numbered lists and RFC 2119 style
             keywords (MUST / MUST NOT / SHOULD / MAY ...) and Japanese legal
             endings (〜なければならない / 〜てはならない / 〜ことができる).
  * llm    : asks a model to split free-form prose (ordinances, product specs).
"""
from __future__ import annotations

import re

from .llm import LLM, extract_json
from .schema import Clause

_KEYWORDS = [
    ("prohibition", r"\b(MUST NOT|SHALL NOT|SHOULD NOT)\b|[てで]はならない|しないこと"),
    ("requirement", r"\b(MUST|SHALL|REQUIRED)\b|なければならない|すること|ものとする"),
    ("permission", r"\b(MAY|OPTIONAL|SHOULD|RECOMMENDED)\b|ことができる"),
]
_ITEM = re.compile(r"^\s*(\d+)[.)]\s+(.*)$")
_SENT = re.compile(r"(?<=[.!?。])\s+|(?<=。)")


def classify(sentence: str) -> tuple[str, bool]:
    for kind, pat in _KEYWORDS:
        if re.search(pat, sentence):
            return kind, True
    return "informative", False


def _sentences(text: str) -> list[str]:
    # protect common abbreviations / version numbers so "1.0.0" does not split
    parts = [s.strip() for s in _SENT.split(text) if s.strip()]
    merged: list[str] = []
    for p in parts:
        if merged and (re.match(r"^[a-z0-9(]", p) or merged[-1].endswith(("e.g.", "i.e.", "etc."))):
            merged[-1] += " " + p
        else:
            merged.append(p)
    return merged


def split_rules(spec_text: str, source: str = "spec.md", prefix: str = "S") -> list[Clause]:
    """Numbered items become S-<n>; each keyword sentence inside becomes S-<n>.<k>."""
    items: list[tuple[str, str]] = []
    current_num, buf = None, []
    para = 0
    for line in spec_text.splitlines():
        m = _ITEM.match(line)
        if m:
            if current_num is not None:
                items.append((current_num, " ".join(buf)))
            current_num, buf = m.group(1), [m.group(2)]
        elif current_num is not None and line.strip() and not line.startswith("#"):
            buf.append(line.strip())
        elif current_num is not None and not line.strip():
            items.append((current_num, " ".join(buf)))
            current_num, buf = None, []
    if current_num is not None:
        items.append((current_num, " ".join(buf)))

    if not items:  # no numbered list: fall back to paragraphs
        for block in re.split(r"\n\s*\n", spec_text):
            if block.strip() and not block.lstrip().startswith("#"):
                para += 1
                items.append((f"P{para}", " ".join(block.split())))

    clauses: list[Clause] = []
    for num, text in items:
        k = 0
        for sent in _sentences(text):
            kind, testable = classify(sent)
            if not testable:
                continue
            k += 1
            clauses.append(Clause(id=f"{prefix}-{num}.{k}", text=sent, source=f"{source}#{num}",
                                  kind=kind, testable=True))
        if k == 0:
            clauses.append(Clause(id=f"{prefix}-{num}", text=text, source=f"{source}#{num}",
                                  kind="informative", testable=False))
    return clauses


SPLIT_SYSTEM = "You turn specifications into atomic, individually testable clauses. Output JSON only."

SPLIT_PROMPT = """Split the specification below into atomic clauses.

Rules:
- One clause = one checkable behaviour (one obligation, prohibition or permission).
- Keep the spec's own wording as much as possible; do not add requirements.
- id: "{prefix}-<section>.<n>" using the spec's own numbering where it has one.
- kind: requirement | prohibition | permission | definition | informative
- testable: false for definitions and prose that describe no behaviour.

Return a JSON array of objects with keys: id, text, kind, testable, source.

<spec source="{source}">
{spec}
</spec>"""


def split_llm(spec_text: str, llm: LLM, source: str = "spec.md", prefix: str = "S") -> list[Clause]:
    data = extract_json(llm.complete(SPLIT_PROMPT.format(spec=spec_text, source=source, prefix=prefix),
                                     system=SPLIT_SYSTEM))
    out = []
    for d in data:
        out.append(Clause(id=str(d["id"]), text=d["text"], source=d.get("source", source),
                          kind=d.get("kind", "requirement"), testable=bool(d.get("testable", True))))
    return out

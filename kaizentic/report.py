"""report.json (for the dashboard) and report.md (for the PR comment)."""
from __future__ import annotations

from datetime import datetime, timezone

ICON = {"holds": "✅", "violated": "❌", "disputed": "❓", "broken": "⚠️", "untested": "·"}


def build_report(spec: str, clauses, verdicts: list[dict], inbox: list[dict], cov: dict | None,
                 targets: list[str]) -> dict:
    summary = {k: sum(1 for v in verdicts if v["overall"] == k) for k in ICON}
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "spec": spec,
        "targets": targets,
        "clauses_total": len(clauses),
        "clauses_testable": sum(1 for c in clauses if c.testable),
        "summary": summary,
        "verdicts": verdicts,
        "inbox": inbox,
        "coverage": cov,
        "differential": [v["clause_id"] for v in verdicts if v["implementations_disagree"]],
    }


def to_markdown(rep: dict) -> str:
    L = [f"## Kaizentic — {rep['spec']}", ""]
    cov = rep.get("coverage")
    if cov:
        parts = [f"**{name}**: {d['coverage_pct']}% ({d['killed']}/{cov['mutants_live']})"
                 for name, d in cov["suites"].items()]
        L += ["**Intent coverage** (spec mutants caught): " + " · ".join(parts), ""]
    s = rep["summary"]
    L += [f"{ICON['holds']} {s['holds']} hold · {ICON['violated']} {s['violated']} violated · "
          f"{ICON['disputed']} {s['disputed']} ambiguous · {ICON['broken']} {s['broken']} broken property", ""]
    targets = rep["targets"]
    L += ["| Clause | " + " | ".join(targets) + " | Counterexample |",
          "| --- | " + " | ".join("---" for _ in targets) + " | --- |"]
    for v in rep["verdicts"]:
        cells = [ICON.get(v["per_target"].get(t, "untested"), "·") for t in targets]
        ce = ""
        for t in targets:
            if v["counterexamples"].get(t):
                ce = f"`{t}`: `{v['counterexamples'][t][0]}`".replace("|", "\\|")
                break
        text = v["text"][:70] + ("…" if len(v["text"]) > 70 else "")
        L.append(f"| **{v['clause_id']}** {text} | " + " | ".join(cells) + f" | {ce} |")
    if rep["differential"]:
        L += ["", "**Implementations disagree on:** " + ", ".join(rep["differential"])]
    if rep["inbox"]:
        L += ["", "### Needs a human decision"]
        for item in rep["inbox"]:
            L.append(f"- **{item['clause_id']}** — {item['question']}")
            for vnum, r in sorted(item["readings"].items()):
                L.append(f"  - variant {vnum}: {r['note'] or r['file']}")
            L.append(f"  - decide with: `kaizentic decide {item['clause_id']} --keep <variant> --note \"...\"`")
    if cov:
        surv = {n: d["survivors"] for n, d in cov["suites"].items() if d["survivors"]}
        if surv:
            L += ["", "<details><summary>Surviving mutants</summary>", ""]
            for n, ss in surv.items():
                L.append(f"- {n}: " + ", ".join(ss))
            L += ["", "</details>"]
    return "\n".join(L) + "\n"


def badge(rep: dict) -> dict:
    """shields.io endpoint JSON: https://img.shields.io/endpoint?url=<raw url of badge.json>"""
    cov = (rep.get("coverage") or {}).get("suites", {}).get("intent", {}).get("coverage_pct")
    violated = rep["summary"].get("violated", 0)
    msg = (f"{cov:g}%" if cov is not None else "n/a") + (f" · {violated} violated" if violated else "")
    color = "red" if violated else ("brightgreen" if (cov or 0) >= 90 else "yellow" if (cov or 0) >= 60 else "orange")
    return {"schemaVersion": 1, "label": "intent coverage", "message": msg, "color": color}

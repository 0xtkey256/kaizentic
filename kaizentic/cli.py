"""Kaizentic command line.

  kaizentic split SPEC [--llm] [-o clauses.json]
  kaizentic formalize [--variants 3]          (needs an LLM)
  kaizentic check                             run properties on every adapter -> verdicts + inbox
  kaizentic mutate [--generate]               spec mutation -> intent coverage
  kaizentic decide CLAUSE --keep N --note ""  answer an inbox item
  kaizentic repair [--target T] [--clause C]  fix violated clauses with the coding model, no regressions
  kaizentic all                               check + mutate + report

Settings come from kaizentic.toml in the working directory (see examples/semver).
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
import tomllib
from pathlib import Path

from . import ambiguity, formalize, mutate, repair, report, split
from .llm import LLM
from .runner import LocalRunner, run_many
from .schema import load_clauses, save_clauses, save_json

OUT = Path(".kaizentic")


def load_config(path: str = "kaizentic.toml") -> dict:
    p = Path(path)
    cfg = tomllib.loads(p.read_text()) if p.exists() else {}
    cfg.setdefault("spec", "spec.md")
    cfg.setdefault("clauses", ".kaizentic/clauses.json")
    cfg.setdefault("harness", ".")
    cfg.setdefault("properties", "properties")
    cfg.setdefault("mutants", "mutants")
    cfg.setdefault("adapters", {})
    cfg.setdefault("suites", {})
    cfg.setdefault("max_examples", 200)
    return cfg


def _runner(cfg) -> LocalRunner:
    return LocalRunner(max_examples=int(cfg["max_examples"]))


def _props(cfg) -> list[str]:
    files = formalize.collect_property_files(cfg["properties"])
    return ambiguity.apply_decisions(files, OUT / "decisions.json")


def kaizen_log(kind: str, clause_id: str | None = None, target: str | None = None, summary: str = "",
               diff: str | None = None) -> None:
    """Append one event to .kaizentic/kaizen.jsonl (read by the Andon board's Kaizen log)."""
    from datetime import datetime, timezone
    OUT.mkdir(parents=True, exist_ok=True)
    rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "kind": kind, "clause_id": clause_id,
           "target": target, "summary": summary, "diff": diff}
    with open(OUT / "kaizen.jsonl", "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _clarifications(cfg) -> str:
    p = Path(cfg["harness"]) / "spec.clarifications.md"
    return p.read_text() if p.exists() else ""


def cmd_split(a, cfg):
    text = Path(a.spec or cfg["spec"]).read_text()
    prefix = cfg.get("clause_prefix", "S")
    clauses = (split.split_llm(text, LLM(), prefix=prefix) if a.llm
               else split.split_rules(text, Path(a.spec or cfg["spec"]).name, prefix=prefix))
    out = a.output or cfg["clauses"]
    save_clauses(out, clauses, spec=a.spec or cfg["spec"])
    print(f"{len(clauses)} clauses ({sum(c.testable for c in clauses)} testable) -> {out}")


def cmd_formalize(a, cfg):
    clauses = _clauses(cfg)
    if a.only:
        clauses = [c for c in clauses if c.id in a.only.split(",")]
    llm = LLM()
    out_dir = a.out or cfg["properties"]
    print(f"Kata: formalizing {sum(c.testable for c in clauses)} clauses x {a.variants} independent variants "
          f"with {llm.name} ...")
    files = formalize.formalize_all(clauses, llm, cfg["harness"], out_dir, a.variants,
                                    spec=Path(cfg["spec"]).read_text(), clarifications=_clarifications(cfg))
    save_json(OUT / "properties.json", files)
    print(f"{len(files)} property files -> {out_dir}")


def _clauses(cfg):
    if not Path(cfg["clauses"]).exists():  # first run: split the spec with the offline rules
        text = Path(cfg["spec"]).read_text()
        save_clauses(cfg["clauses"], split.split_rules(text, Path(cfg["spec"]).name,
                                                       prefix=cfg.get("clause_prefix", "S")), spec=cfg["spec"])
    return load_clauses(cfg["clauses"])


LABEL = {"holds": "holds", "violated": "VIOLATED", "disputed": "ANDON", "broken": "BROKEN", "untested": "untested"}


def _votes(v, target: str) -> str:
    st = {k: s for k, s in v.variants.get(target, {}).items() if int(k) not in v.suspects}
    ran = [s for s in st.values() if s != "skipped"]
    if not ran:
        return f"{target}: no trusted property"
    if all(s == "passed" for s in ran):
        return f"{target}: {len(ran)}/{len(ran)} variants hold"
    return f"{target}: {sum(s == 'failed' for s in ran)}/{len(ran)} variants found a counterexample"


def cmd_check(a, cfg, quiet: bool = False):
    clauses = _clauses(cfg)
    props = _props(cfg)
    runner = _runner(cfg)
    suspects = None
    if cfg.get("reference"):
        ref = runner.run(props, cfg["reference"], cfg["harness"], "reference")
        save_json(OUT / "runs" / "reference.json", ref)
        suspects = ambiguity.suspects_from_reference(ref)
    runs = run_many(runner, props, cfg["adapters"], cfg["harness"])
    for t, r in runs.items():
        save_json(OUT / "runs" / f"{t}.json", r)
    verdicts = ambiguity.analyze(clauses, runs, suspects, ambiguity.decided_slugs(OUT / "decisions.json"))
    vj = ambiguity.verdicts_json(verdicts)
    box = ambiguity.inbox(verdicts, cfg["properties"])
    save_json(OUT / "verdicts.json", vj)
    save_json(OUT / "inbox.json", box)
    write_report(cfg, clauses, vj, box)
    if quiet:
        return clauses, vj, box
    n_testable = sum(c.testable for c in clauses)
    print(f"Kata    {cfg['spec']}: {n_testable} testable clauses, {len(props)} properties "
          f"(independent variants per clause, {cfg['properties']}/)")
    if suspects is not None:
        bad = sum(len(x) for x in suspects.values())
        print(f"Oracle  {cfg['reference']}: {len(props) - bad}/{len(props)} properties agree with the reference"
              + (f", {bad} contradict it -> Andon" if bad else ""))
    for v in verdicts:
        if v.overall == "disputed" and v.suspects:
            agree = sorted(int(k) for k in next(iter(v.variants.values()), {}) if int(k) not in v.suspects)
            detail = (f"variants read it differently: v{', v'.join(map(str, sorted(v.suspects)))} contradict the "
                      f"reference" + (f", v{', v'.join(map(str, agree))} agree" if agree else ""))
        else:
            detail = "   ".join(_votes(v, t) for t in v.per_target)
        print(f"  {report.ICON[v.overall]} {v.clause_id:7} {LABEL[v.overall]:9} {detail}")
    bad = [v for v in verdicts if v.overall == "violated"]
    if bad:
        print(f"Jidoka  line stopped: {', '.join(v.clause_id for v in bad)} violated")
        first = bad[0]
        t, ces = next(iter(first.counterexamples.items()), (None, []))
        if ces:
            print(f"        e.g. {first.clause_id} in {t}: {ces[0][:220]}")
    else:
        print("Jidoka  line running: no clause violated")
    if box:
        print(f"Andon   {len(box)} clause{'s' if len(box) != 1 else ''} need{'s' if len(box) == 1 else ''} you: "
              + "; ".join(f"kaizentic decide {i['clause_id']} --keep <variant> --note \"...\"" for i in box))
    return clauses, vj, box


def cmd_mutate(a, cfg):
    if getattr(a, "generate", False):
        clauses = [c for c in load_clauses(cfg["clauses"]) if c.testable]
        api_md = (Path(cfg["harness"]) / "api.md").read_text()
        llm = LLM()
        print(f"Kaizen  generating spec mutants (plausible misreadings) with {llm.name} ...")
        mutate.generate_mutants(clauses, llm, api_md, cfg["mutants"], spec=Path(cfg["spec"]).read_text())
    mutants = mutate.load_mutants(cfg["mutants"])
    suites = {"intent": _props(cfg)}
    for name, pattern in cfg["suites"].items():
        suites[name] = sorted(glob.glob(pattern))
    # intent coverage measures the test suites, so mutate a correct implementation when there is one
    bases = {"reference": cfg["reference"]} if cfg.get("reference") else cfg["adapters"]
    res = mutate.run_mutation(_runner(cfg), mutants, bases, suites, cfg["harness"])
    cov = mutate.coverage(res, list(suites))
    save_json(OUT / "mutants.json", mutate.results_json(res))
    save_json(OUT / "coverage.json", cov)
    print(f"Mutants {cov['mutants_live']} live, {cov['mutants_equivalent']} equivalent (dropped), "
          f"applied to {', '.join(bases.values())}")
    for name, d in cov["suites"].items():
        print(f"  {name:12} intent coverage {d['coverage_pct']}%  ({d['killed']}/{cov['mutants_live']})")
    return cov


def cmd_decide(a, cfg):
    d = ambiguity.record_decision(OUT / "decisions.json", a.clause, a.keep, a.note,
                                  Path(cfg["harness"]) / "spec.clarifications.md")
    slug = a.clause.replace("-", "_").replace(".", "_")
    kaizen_log("decision", a.clause, None, f"Human decided: {a.note} (variant {a.keep} kept as regression property)")
    print(f"Kaizen  {a.clause}: variant {d['keep_variant']} is now the permanent regression property "
          f"({cfg['properties']}/test_{slug}__v{d['keep_variant']}.py); the answer is written into "
          f"spec.clarifications.md, so every future run starts from it")


def cmd_repair(a, cfg):
    clauses = {c.id: c for c in load_clauses(cfg["clauses"])}
    clar_path = Path(cfg["harness"]) / "spec.clarifications.md"
    clar = clar_path.read_text() if clar_path.exists() else ""
    targets = [a.target] if a.target else list(cfg["adapters"])
    _, vj, _ = cmd_check(a, cfg)
    todo = [v for v in vj if v["overall"] == "violated" and (not a.clause or v["clause_id"] == a.clause)]
    results = []
    for v in todo:
        for t in targets:
            if v["per_target"].get(t) != "violated":
                continue
            print(f"repairing {v['clause_id']} in {t} ...")
            r = repair.repair_clause(clauses[v["clause_id"]], cfg["adapters"][t], _props(cfg), cfg["harness"],
                                     _runner(cfg), LLM(), t, clar, a.max_rounds, OUT)
            results.append(r)
            if r.fixed and r.diff:
                kaizen_log("fix", r.clause_id, t, f"{r.clause_id} fixed in {t} after {len(r.attempts)} round(s), "
                           f"no regressions", r.diff)
            last = r.attempts[-1] if r.attempts else None
            print(f"  {'fixed' if r.fixed else 'NOT fixed'} after {len(r.attempts)} round(s)"
                  + (f"; regressions: {last.regressions}" if last and last.regressions else ""))
    save_json(OUT / "repairs.json", repair.results_json(results))
    print(f"{sum(r.fixed for r in results)}/{len(results)} fixed; diffs in {OUT / 'repairs'}")


def write_report(cfg, clauses, vj, box, cov=None) -> dict:
    """report.json (Andon board), report.md (PR comment), badge.json (shields.io endpoint).
    `check` alone keeps the last measured coverage so the board never loses its gauges."""
    if cov is None and (OUT / "coverage.json").exists():
        cov = json.loads((OUT / "coverage.json").read_text())
    rep = report.build_report(cfg["spec"], clauses, vj, box, cov, list(cfg["adapters"]))
    rep["reference"] = cfg.get("reference")
    rep["properties_dir"] = cfg["properties"]
    save_json(OUT / "report.json", rep)
    (OUT / "report.md").write_text(report.to_markdown(rep))
    save_json(OUT / "badge.json", report.badge(rep))
    return rep


def cmd_all(a, cfg):
    clauses, vj, box = cmd_check(a, cfg)
    cov = cmd_mutate(a, cfg) if not a.no_mutate else None
    write_report(cfg, clauses, vj, box, cov)
    print(f"report -> {OUT / 'report.md'}, {OUT / 'report.json'}, {OUT / 'badge.json'}")
    return clauses, vj, box


def cmd_andon(a, cfg):
    from . import andon
    andon.serve(port=a.port, data_dir=OUT, open_browser=not a.no_browser)


# Layer 2 (factory shield, intent_ci/) owns these subcommands; forward them unchanged.
SHIELD_COMMANDS = {"scan", "test", "proxy", "probe", "mcp", "pin", "serve"}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] in SHIELD_COMMANDS:
        from intent_ci.cli import main as shield_main
        return shield_main(argv)
    ap = argparse.ArgumentParser(prog="kaizentic", description="CI for intent: test code against its spec.")
    ap.add_argument("-c", "--config", default="kaizentic.toml")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("split"); s.add_argument("spec", nargs="?"); s.add_argument("--llm", action="store_true")
    s.add_argument("-o", "--output")
    f = sub.add_parser("formalize"); f.add_argument("--variants", type=int, default=3); f.add_argument("--only")
    f.add_argument("--out", help="write property files here instead of the configured folder")
    sub.add_parser("check")
    m = sub.add_parser("mutate"); m.add_argument("--generate", action="store_true")
    d = sub.add_parser("decide"); d.add_argument("clause"); d.add_argument("--keep", type=int, required=True)
    d.add_argument("--note", required=True)
    rp = sub.add_parser("repair"); rp.add_argument("--target"); rp.add_argument("--clause")
    rp.add_argument("--max-rounds", type=int, default=3)
    al = sub.add_parser("all"); al.add_argument("--generate", action="store_true")
    al.add_argument("--no-mutate", action="store_true")
    an = sub.add_parser("andon", help="open the Andon board (lamps per clause, coverage gauges, inbox, Kaizen log)")
    an.add_argument("--port", type=int, default=8765); an.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    out = {"split": cmd_split, "formalize": cmd_formalize, "check": cmd_check, "mutate": cmd_mutate,
           "decide": cmd_decide, "repair": cmd_repair, "all": cmd_all, "andon": cmd_andon}[a.cmd](a, cfg)
    if a.cmd in ("check", "all"):  # Jidoka: a violated clause stops the line (non-zero exit)
        _, vj, _ = out
        return 1 if any(v["overall"] == "violated" for v in vj) else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())

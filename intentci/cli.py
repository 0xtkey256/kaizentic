"""Intent CI command line.

  intentci split SPEC [--llm] [-o clauses.json]
  intentci formalize [--variants 3]          (needs an LLM)
  intentci check                             run properties on every adapter -> verdicts + inbox
  intentci mutate [--generate]               spec mutation -> intent coverage
  intentci decide CLAUSE --keep N --note ""  answer an inbox item
  intentci all                               check + mutate + report

Settings come from intentci.toml in the working directory (see examples/semver).
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
import tomllib
from pathlib import Path

from . import ambiguity, formalize, mutate, report, split
from .llm import LLM
from .runner import LocalRunner, run_many
from .schema import load_clauses, save_clauses, save_json

OUT = Path(".intentci")


def load_config(path: str = "intentci.toml") -> dict:
    p = Path(path)
    cfg = tomllib.loads(p.read_text()) if p.exists() else {}
    cfg.setdefault("spec", "spec.md")
    cfg.setdefault("clauses", ".intentci/clauses.json")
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


def cmd_split(a, cfg):
    text = Path(a.spec or cfg["spec"]).read_text()
    clauses = split.split_llm(text, LLM()) if a.llm else split.split_rules(text, Path(a.spec or cfg["spec"]).name)
    out = a.output or cfg["clauses"]
    save_clauses(out, clauses, spec=a.spec or cfg["spec"])
    print(f"{len(clauses)} clauses ({sum(c.testable for c in clauses)} testable) -> {out}")


def cmd_formalize(a, cfg):
    clauses = load_clauses(cfg["clauses"])
    if a.only:
        clauses = [c for c in clauses if c.id in a.only.split(",")]
    files = formalize.formalize_all(clauses, LLM(), cfg["harness"], cfg["properties"], a.variants)
    save_json(OUT / "properties.json", files)
    print(f"{len(files)} property files -> {cfg['properties']}")


def cmd_check(a, cfg):
    clauses = load_clauses(cfg["clauses"])
    runs = run_many(_runner(cfg), _props(cfg), cfg["adapters"], cfg["harness"])
    for t, r in runs.items():
        save_json(OUT / "runs" / f"{t}.json", r)
    verdicts = ambiguity.analyze(clauses, runs)
    vj = ambiguity.verdicts_json(verdicts)
    box = ambiguity.inbox(verdicts, cfg["properties"])
    save_json(OUT / "verdicts.json", vj)
    save_json(OUT / "inbox.json", box)
    for v in verdicts:
        print(f"{report.ICON[v.overall]} {v.clause_id:8} " +
              "  ".join(f"{t}={s}" for t, s in v.per_target.items()))
    print(f"inbox: {len(box)} item(s) -> {OUT / 'inbox.json'}")
    return clauses, vj, box


def cmd_mutate(a, cfg):
    if getattr(a, "generate", False):
        clauses = [c for c in load_clauses(cfg["clauses"]) if c.testable]
        api_md = (Path(cfg["harness"]) / "api.md").read_text()
        mutate.generate_mutants(clauses, LLM(), api_md, cfg["mutants"])
    mutants = mutate.load_mutants(cfg["mutants"])
    suites = {"intent": _props(cfg)}
    for name, pattern in cfg["suites"].items():
        suites[name] = sorted(glob.glob(pattern))
    res = mutate.run_mutation(_runner(cfg), mutants, cfg["adapters"], suites, cfg["harness"])
    cov = mutate.coverage(res, list(suites))
    save_json(OUT / "mutants.json", mutate.results_json(res))
    save_json(OUT / "coverage.json", cov)
    print(f"mutants: {cov['mutants_live']} live, {cov['mutants_equivalent']} equivalent")
    for name, d in cov["suites"].items():
        print(f"  {name:12} intent coverage {d['coverage_pct']}%  ({d['killed']}/{cov['mutants_live']})")
    return cov


def cmd_decide(a, cfg):
    d = ambiguity.record_decision(OUT / "decisions.json", a.clause, a.keep, a.note,
                                  Path(cfg["harness"]) / "spec.clarifications.md")
    print(f"{a.clause}: keep variant {d['keep_variant']} — recorded; clarification added to the spec")


def cmd_all(a, cfg):
    clauses, vj, box = cmd_check(a, cfg)
    cov = cmd_mutate(a, cfg) if not a.no_mutate else None
    rep = report.build_report(cfg["spec"], clauses, vj, box, cov, list(cfg["adapters"]))
    save_json(OUT / "report.json", rep)
    (OUT / "report.md").write_text(report.to_markdown(rep))
    print(f"report -> {OUT / 'report.md'}, {OUT / 'report.json'}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="intentci", description="CI for intent: test code against its spec.")
    ap.add_argument("-c", "--config", default="intentci.toml")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("split"); s.add_argument("spec", nargs="?"); s.add_argument("--llm", action="store_true")
    s.add_argument("-o", "--output")
    f = sub.add_parser("formalize"); f.add_argument("--variants", type=int, default=3); f.add_argument("--only")
    sub.add_parser("check")
    m = sub.add_parser("mutate"); m.add_argument("--generate", action="store_true")
    d = sub.add_parser("decide"); d.add_argument("clause"); d.add_argument("--keep", type=int, required=True)
    d.add_argument("--note", required=True)
    al = sub.add_parser("all"); al.add_argument("--generate", action="store_true")
    al.add_argument("--no-mutate", action="store_true")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    {"split": cmd_split, "formalize": cmd_formalize, "check": cmd_check, "mutate": cmd_mutate,
     "decide": cmd_decide, "all": cmd_all}[a.cmd](a, cfg)


if __name__ == "__main__":
    sys.exit(main())

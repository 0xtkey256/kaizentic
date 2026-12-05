"""pytest plugin used by every runner (local or Docker).

  * loads the adapter at $KAIZENTIC_ADAPTER and exposes it as the module `impl`
  * sets a deterministic Hypothesis profile
  * writes one JSON line per test to $KAIZENTIC_RESULTS

Load with:  pytest -p kaizentic.pytest_plugin ...
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys

from .schema import parse_test_name


def _load_adapter() -> None:
    path = os.environ.get("KAIZENTIC_ADAPTER")
    if not path:
        return
    spec = importlib.util.spec_from_file_location("impl", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["impl"] = mod
    spec.loader.exec_module(mod)


def pytest_configure(config):
    _load_adapter()
    try:
        from hypothesis import HealthCheck, Phase, settings

        settings.register_profile(
            "kaizentic",
            max_examples=int(os.environ.get("KAIZENTIC_MAX_EXAMPLES", "200")),
            deadline=None,
            derandomize=True,
            suppress_health_check=list(HealthCheck),
            print_blob=False,
            phases=[Phase.explicit, Phase.reuse, Phase.generate, Phase.target, Phase.shrink],
        )
        settings.load_profile("kaizentic")
    except ImportError:
        pass


_FALSIFY = re.compile(r"(?:Falsifying example|Failing test case): (.*)", re.S)


def _counterexample(text: str) -> str | None:
    """Pull Hypothesis' minimal failing call out of the report, as one line."""
    lines = [re.sub(r"^E\s?", "", l) for l in text.splitlines()]
    m = _FALSIFY.search("\n".join(lines))
    if not m:
        return None
    body, depth, out = m.group(1), 0, []
    for ch in body:  # read up to the matching close paren of the call
        out.append(ch)
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                break
    ce = "".join(out)
    ce = "\n".join(l.split("  #")[0] for l in ce.splitlines())  # drop Hypothesis comments
    ce = re.sub(r"\s+", " ", ce)
    ce = re.sub(r"\(\s+", "(", re.sub(r",?\s*\)", ")", ce))
    draws = re.findall(r"^\s*(Draw \d+(?: \([^)]*\))?: .*)$", "\n".join(lines), re.M)
    if draws:
        ce += "; " + "; ".join(d.strip() for d in draws)
    return ce[:500]


def _message(text: str) -> str | None:
    for line in text.splitlines():
        if line.startswith("E "):
            return line[1:].strip()[:300]
    lines = [l for l in text.strip().splitlines() if l.strip()]
    return lines[-1][:300] if lines else None


def pytest_runtest_logreport(report):
    out = os.environ.get("KAIZENTIC_RESULTS")
    if not out:
        return
    if report.when == "call" or (report.when == "setup" and report.outcome != "passed"):
        name = report.nodeid.split("::")[-1]
        clause, variant = parse_test_name(name)
        if report.passed:
            status, text = "passed", ""
        elif report.skipped:
            status, text = "skipped", str(report.longrepr)
        else:
            status = "failed" if report.when == "call" else "error"
            text = report.longreprtext
            # an exception that is not an assertion = the property itself is broken
            if status == "failed" and "AssertionError" not in text and "Falsifying" not in text:
                status = "error"
        rec = {
            "test_id": report.nodeid, "clause_id": clause, "variant": variant, "status": status,
            "counterexample": _counterexample(text) if text else None,
            "message": _message(text) if text else None, "duration_s": round(report.duration, 3),
        }
        with open(out, "a") as f:
            f.write(json.dumps(rec) + "\n")

"""Runners execute property files against one adapter and return a RunResult.

Contract (any runner, e.g. Johnny's Docker runner, must honour it):
    run(test_files, adapter, harness_dir, target) -> RunResult  (== results.json)

The local runner below is the reference implementation: a pytest subprocess
with the Kaizentic plugin. A Docker runner should run the exact same command
inside the container and return the same JSON.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Protocol

from .schema import RunResult, TestResult

PKG_ROOT = Path(__file__).resolve().parent.parent


class Runner(Protocol):
    name: str

    def run(self, test_files: list[str], adapter: str, harness_dir: str, target: str) -> RunResult: ...


def pytest_command(test_files: list[str]) -> list[str]:
    return [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "kaizentic.pytest_plugin",
            "--no-header", "-rN", *test_files]


class LocalRunner:
    name = "local"

    def __init__(self, timeout_s: int = 300, max_examples: int = 200):
        self.timeout_s = timeout_s
        self.max_examples = max_examples

    def run(self, test_files: list[str], adapter: str, harness_dir: str, target: str) -> RunResult:
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as tmp:
            out = tmp.name
        env = dict(os.environ)
        env.update({
            "KAIZENTIC_ADAPTER": str(Path(adapter).resolve()),
            "KAIZENTIC_RESULTS": out,
            "KAIZENTIC_MAX_EXAMPLES": str(self.max_examples),
            "PYTHONPATH": os.pathsep.join([str(Path(harness_dir).resolve()), str(PKG_ROOT),
                                           env.get("PYTHONPATH", "")]),
            "PYTHONDONTWRITEBYTECODE": "1",
        })
        try:
            subprocess.run(pytest_command([str(Path(f).resolve()) for f in test_files]), env=env,
                           cwd=harness_dir, capture_output=True, text=True, timeout=self.timeout_s)
        except subprocess.TimeoutExpired:
            pass
        results = []
        if os.path.exists(out):
            with open(out) as f:
                results = [TestResult(**json.loads(l)) for l in f if l.strip()]
            os.unlink(out)
        return RunResult(target=target, adapter=str(adapter), results=results, runner=self.name)


def run_many(runner: Runner, test_files: list[str], adapters: dict[str, str], harness_dir: str,
             workers: int = 4) -> dict[str, RunResult]:
    """Run the same tests against several implementations in parallel."""
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {t: ex.submit(runner.run, test_files, a, harness_dir, t) for t, a in adapters.items()}
        return {t: f.result() for t, f in futs.items()}

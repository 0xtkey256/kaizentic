"""Agent-native setup for someone else's repo.

  kaizentic init     inspect the repo, print a precise brief for the user's own coding agent
  kaizentic doctor   validate what the agent wrote, with a smoke property

Kaizentic does not guess your API. Your coding agent already knows your repo; `init` tells it exactly
which four files to write (api.md, harness.py, one adapter, kaizentic.toml), and `doctor` checks them.
"""
from __future__ import annotations

import ast
import importlib.util
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SPEC_WORDS = re.compile(r"\b(MUST NOT|MUST|SHALL NOT|SHALL|REQUIRED|SHOULD|MAY)\b|なければならない|てはならない|ことができる")
SKIP = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build", ".kaizentic", ".tox", "site-packages"}


def _files(repo: Path, pattern: str, limit: int = 2000):
    n = 0
    for p in repo.rglob(pattern):
        if any(part in SKIP or part.startswith(".") and part not in (".", "..") for part in p.relative_to(repo).parts[:-1]):
            continue
        yield p
        n += 1
        if n >= limit:
            return


def spec_candidates(repo: Path) -> list[tuple[int, str]]:
    out = []
    for p in _files(repo, "*.md"):
        try:
            n = len(SPEC_WORDS.findall(p.read_text(errors="replace")))
        except OSError:
            continue
        if n:
            out.append((n, str(p.relative_to(repo))))
    return sorted(out, reverse=True)[:8]


def public_functions(repo: Path, limit: int = 40) -> list[str]:
    out = []
    for p in _files(repo, "*.py"):
        rel = p.relative_to(repo)
        if (rel.parts[0] in ("tests", "test", "examples", "scripts") or p.name.startswith("test_")
                or p.name in ("setup.py", "harness.py", "conftest.py")
                or any(x.startswith(("mutants", "properties", "adapters")) for x in rel.parts[:-1])):
            continue
        try:
            tree = ast.parse(p.read_text(errors="replace"))
        except (SyntaxError, ValueError):
            continue
        mod = ".".join(rel.with_suffix("").parts).replace(".__init__", "")
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not n.name.startswith("_"):
                args = [a.arg for a in n.args.args] if not isinstance(n, ast.ClassDef) else []
                out.append(f"{mod}.{n.name}" + (f"({', '.join(args)})" if not isinstance(n, ast.ClassDef) else " (class)"))
    for p in list(_files(repo, "*.ts"))[:300] + list(_files(repo, "*.js"))[:300]:
        for m in re.finditer(r"export\s+(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)", p.read_text(errors="replace")):
            out.append(f"{p.relative_to(repo)}:{m.group(1)}({m.group(2).strip()[:60]})")
    return out[:limit]


def init_brief(repo: Path, here: Path) -> str:
    specs = spec_candidates(repo)
    funcs = public_functions(repo)
    agent_files = [f for f in ("AGENTS.md", "CLAUDE.md", ".cursorrules", "README.md") if (repo / f).exists()]
    folder = here.relative_to(repo) if here.is_relative_to(repo) and here != repo else Path("kaizentic")
    spec_line = (f"`{specs[0][1]}` ({specs[0][0]} MUST/SHALL/SHOULD/MAY sentences)" if specs else
                 "none found: write `SPEC.md` from the README/AGENTS.md, one numbered rule per line, each with MUST/MUST NOT")
    L = [f"# Kaizentic setup brief for your coding agent ({repo.name})", "",
         "Paste this to your coding agent (Claude Code, Codex, Cursor). It writes four small files; "
         "Kaizentic does the rest. Do not write tests yourself: Kaizentic generates them from the spec.", "",
         "## What I found", "",
         f"- Spec: {spec_line}"]
    for n, f in specs[1:5]:
        L.append(f"  - also: `{f}` ({n})")
    if agent_files:
        L.append(f"- Context for you: {', '.join(f'`{f}`' for f in agent_files)}")
    if funcs:
        L.append("- Public API candidates (pick the functions the spec talks about):")
        L += [f"  - `{f}`" for f in funcs[:25]]
    spec_rel = specs[0][1] if specs else "SPEC.md"
    L += ["", f"## Write these files in `{folder}/`", "",
          "1. **`kaizentic.toml`**:", "", "```toml",
          f'spec = "{Path("..") / spec_rel if folder != Path(".") else spec_rel}"   # path from this folder',
          'clause_prefix = "S"', 'clauses = ".kaizentic/clauses.json"', 'harness = "."',
          'properties = "properties_llm"', 'mutants = "mutants_llm"', "max_examples = 200", "",
          "[adapters]", 'mine = "adapters/mine.py"', "", "[suites]",
          'unit_tests = "../tests/test_*.py"   # your existing tests, scored by intent coverage (optional)',
          "```", "",
          "2. **`api.md`**: the functions a property may call on `impl`, with argument and return types, how "
          "invalid input is reported (exception type or error value), and one example call each. Only what the "
          "spec talks about; 5 to 15 lines is typical.", "",
          "3. **`adapters/mine.py`**: imports the real code and re-exports exactly the functions in `api.md` "
          "(thin wrappers only, no logic). Tests import it as `impl`.", "",
          "4. **`harness.py`**: Hypothesis strategies for the inputs the spec talks about. Put their names in "
          "`__all__` and give each strategy a `#: one-line description` comment on the line above it. Add "
          "`probe_inputs() -> list[(function_name, args_tuple)]` with ~200 deterministic calls near every "
          "boundary in the spec (used to drop equivalent mutants).", "",
          "Rules: never edit the spec to make code pass; keep the adapter free of logic; use only the standard "
          "library and `hypothesis` in harness.py.", "",
          "## Then run", "", "```bash", f"cd {folder}", "kaizentic doctor                 # checks the four files with a smoke property",
          "kaizentic formalize              # spec clauses -> 3 independent properties each (your claude login or API key)",
          "kaizentic check                  # verdict per clause; LINE STOPPED shows the counterexample",
          "kaizentic mutate --generate      # intent coverage of your tests vs Kaizentic",
          "kaizentic install-hook --project ..   # optional: your agent cannot say done while a clause is violated",
          "```", ""]
    return "\n".join(L)


# ------------------------------------------------------------------ doctor
def _load(path: Path, name: str):
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def doctor(cfg: dict, split_fn) -> list[tuple[bool, str]]:
    checks: list[tuple[bool, str]] = []

    def ok(cond, msg):
        checks.append((bool(cond), msg))
        return bool(cond)

    spec = Path(cfg["spec"])
    if ok(spec.exists(), f"spec {spec}"):
        clauses = split_fn(spec.read_text(), spec.name, prefix=cfg.get("clause_prefix", "S"))
        n = sum(c.testable for c in clauses)
        ok(n > 0, f"{n} testable clauses (MUST/MUST NOT/SHALL/MAY or 〜なければならない)")
    harness_dir = Path(cfg["harness"])
    api = harness_dir / "api.md"
    called = set()
    if ok(api.exists(), f"{api}"):
        called = set(re.findall(r"impl\.(\w+)", api.read_text()))
        ok(called, f"api.md names functions as impl.<name>: {', '.join(sorted(called)) or 'none found'}")
    hp = harness_dir / "harness.py"
    strategies = []
    if ok(hp.exists(), f"{hp}"):
        try:
            h = _load(hp.resolve(), "kaizentic_doctor_harness")
            strategies = [n for n in getattr(h, "__all__", []) if hasattr(getattr(h, n), "example")]
            ok(strategies, f"harness strategies in __all__: {', '.join(strategies) or 'none'}")
            ok(hasattr(h, "probe_inputs"), "harness.probe_inputs() for mutant equivalence"
               + ("" if hasattr(h, "probe_inputs") else " (optional, recommended)"))
        except Exception as e:  # noqa: BLE001
            ok(False, f"harness.py imports: {type(e).__name__}: {e}")
    ok(cfg["adapters"], f"adapters in config: {', '.join(cfg['adapters']) or 'none'}")
    for name, path in cfg["adapters"].items():
        p = Path(path)
        if not ok(p.exists(), f"adapter {name}: {p}"):
            continue
        try:
            mod = _load(p.resolve(), f"kaizentic_doctor_{name}")
            missing = [f for f in called if not callable(getattr(mod, f, None))]
            ok(not missing, f"adapter {name} exports the api.md functions" + (f" (missing: {missing})" if missing else ""))
        except Exception as e:  # noqa: BLE001
            ok(False, f"adapter {name} imports: {type(e).__name__}: {e}")
            continue
        if strategies:
            ok(_smoke(p, harness_dir, strategies), f"smoke property runs on {name} (impl + every strategy draws)")
    return checks


SMOKE = '''import impl
import harness
from hypothesis import given, settings, strategies as st

@settings(max_examples=5, deadline=None)
@given(st.data())
def test_smoke__v1__harness_and_impl_load(data):
    for name in {names!r}:
        data.draw(getattr(harness, name))
    assert impl is not None
'''


def _smoke(adapter: Path, harness_dir: Path, strategies: list[str]) -> bool:
    import os
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp) / "test_smoke__v1.py"
        t.write_text(SMOKE.format(names=strategies))
        env = dict(os.environ, KAIZENTIC_ADAPTER=str(adapter.resolve()),
                   PYTHONPATH=os.pathsep.join([str(harness_dir.resolve()), str(Path(__file__).resolve().parent.parent),
                                               os.environ.get("PYTHONPATH", "")]))
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p",
                            "kaizentic.pytest_plugin", str(t)], cwd=harness_dir, env=env, capture_output=True,
                           text=True, timeout=120)
        return r.returncode == 0

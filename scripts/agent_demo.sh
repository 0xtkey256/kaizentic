#!/usr/bin/env bash
# Jidoka inside the agent loop: set up a fresh project in which a coding agent works on the
# City Hall permit checker under Kaizentic's Stop hook.
#
#   scripts/agent_demo.sh [DEST] [CHECKER]
#     DEST     project folder to create (default: ~/kaizentic-agent-demo; it is wiped first)
#     CHECKER  the checker to start from. Default: a real model-written one, claude-haiku-5-5's run 1 from
#              findings/green-but-unasked (green on its own tests; reads Article 3 "increased by 10%" as x1.1).
#              Its own test_checker.py comes along as the project's unit tests.
#              examples/cityhall/checker.agent.py is the planted-bug fixture (three violated clauses at once).
#
# Then:  cd DEST && claude          (ask it to finish the checker; it cannot say "done" while a clause is violated)
#        cd DEST && kaizentic andon  (the board, in another terminal; it opens with its key, so the human can click)
#        on the board: A-3.1 -> "Choose 1" (or `kaizentic decide A-3.1 ...`); from then on the line stops on A-3.1
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1:-$HOME/kaizentic-agent-demo}"
CHECKER="${2:-$REPO/findings/green-but-unasked/runs/haiku-5-5-1/checker.py}"
CHECKER="$(cd "$(dirname "$CHECKER")" && pwd)/$(basename "$CHECKER")"
case "$DEST" in ""|"/"|"$HOME"|"$REPO"*) echo "refusing to use $DEST" >&2; exit 2;; esac

rm -rf "$DEST"
mkdir -p "$DEST"
cd "$REPO/examples/cityhall"
cp -R ordinance.md api.md harness.py properties_llm mutants_llm "$DEST/"
cp "$CHECKER" "$DEST/checker.py"
mkdir -p "$DEST/tests"
if [[ -f "$(dirname "$CHECKER")/test_checker.py" ]]; then   # the model's own unit tests
  cp "$(dirname "$CHECKER")/test_checker.py" "$DEST/tests/test_checker.py"
else                                                     # the fixture's hand-written tests
  cp baseline_tests/test_*.py "$DEST/tests/"
fi
cat > "$DEST/kaizentic.toml" <<EOF
# Kaizentic: the ordinance is the judge. Properties were generated from it by kaizentic formalize.
spec = "ordinance.md"
clause_prefix = "A"
clauses = ".kaizentic/clauses.json"
harness = "."
properties = "properties_llm"
mutants = "mutants_llm"   # model-proposed misreadings of the ordinance (kaizentic mutate --generate)
reference = "$REPO/examples/cityhall/reference_checker.py"   # validates the properties (kept outside the agent's folder)
max_examples = 300

[adapters]
checker = "checker.py"

[suites]
agent_tests = "tests/test_*.py"   # the agent's own unit tests, scored by intent coverage
EOF
cat > "$DEST/README.md" <<'EOF'
# Permit checker (City Hall)

`checker.py` implements `review(app)` for the zoning ordinance in `ordinance.md` (API: `api.md`).
Unit tests: `KAIZENTIC_ADAPTER=checker.py python -m pytest -q -p kaizentic.pytest_plugin tests`
EOF
cd "$DEST"
git init -q
git -c user.name=demo -c user.email=demo@example.com add -A
git -c user.name=demo -c user.email=demo@example.com commit -qm "agent-built permit checker, unit tests green"
kaizentic install-hook
# the board's two gauges: intent coverage of the agent's own tests vs Kaizentic's properties (offline)
kaizentic mutate | sed -n '/intent coverage/p'
kaizentic check > /dev/null || true
# the board's "Coding agent" menu: the 12 recorded runs (built by scripts/build_site.py) next to this live folder
if [[ -z "${KAIZENTIC_NO_RUNS:-}" && -f "$REPO/site/data/agents/index.json" ]]; then
  rm -rf .kaizentic/agents && cp -R "$REPO/site/data/agents" .kaizentic/agents
fi
echo "ready: $DEST"

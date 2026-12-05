#!/usr/bin/env bash
# Jidoka inside the agent loop: set up a fresh project in which a coding agent works on the
# City Hall permit checker under Kaizentic's Stop hook.
#
#   scripts/agent_demo.sh [DEST] [CHECKER]
#     DEST     project folder to create (default: ~/kaizentic-agent-demo; it is wiped first)
#     CHECKER  the agent-written checker to start from (default: examples/cityhall/checker.agent.py)
#
# Then:  cd DEST && claude          (ask it to finish the checker; it cannot say "done" while a clause is violated)
#        cd DEST && kaizentic andon  (the board, in another terminal)
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1:-$HOME/kaizentic-agent-demo}"
CHECKER="${2:-$REPO/examples/cityhall/checker.agent.py}"
case "$DEST" in ""|"/"|"$HOME"|"$REPO"*) echo "refusing to use $DEST" >&2; exit 2;; esac

rm -rf "$DEST"
mkdir -p "$DEST"
cd "$REPO/examples/cityhall"
cp -R ordinance.md api.md harness.py properties_llm baseline_tests "$DEST/"
cp "$CHECKER" "$DEST/checker.py"
cat > "$DEST/kaizentic.toml" <<EOF
# Kaizentic: the ordinance is the judge. Properties were generated from it by kaizentic formalize.
spec = "ordinance.md"
clause_prefix = "A"
clauses = ".kaizentic/clauses.json"
harness = "."
properties = "properties_llm"
reference = "$REPO/examples/cityhall/reference_checker.py"   # validates the properties (kept outside the agent's folder)
max_examples = 300

[adapters]
checker = "checker.py"
EOF
cat > "$DEST/README.md" <<'EOF'
# Permit checker (City Hall)

`checker.py` implements `review(app)` for the zoning ordinance in `ordinance.md` (API: `api.md`).
Unit tests: `KAIZENTIC_ADAPTER=checker.py python -m pytest -q -p kaizentic.pytest_plugin baseline_tests`
EOF
cd "$DEST"
git init -q
git -c user.name=demo -c user.email=demo@example.com add -A
git -c user.name=demo -c user.email=demo@example.com commit -qm "agent-built permit checker, unit tests green"
kaizentic install-hook
echo "ready: $DEST"

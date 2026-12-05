#!/usr/bin/env bash
# Kaizentic — City Hall showcase. Run from examples/cityhall.
#   ./demo.sh            full demo (steps 4 needs ANTHROPIC_API_KEY, or KAIZENTIC_PROVIDER=replay)
#   ./demo.sh --no-llm   stop before the repair step
set -euo pipefail
cd "$(dirname "$0")"
step() { printf "\n\033[1;34m== %s\033[0m\n" "$*"; }

# reset to the agent-built checker and a clean state
cp checker.agent.py checker.py
rm -rf .kaizentic/runs .kaizentic/verdicts.json .kaizentic/inbox.json .kaizentic/decisions.json \
       .kaizentic/coverage.json .kaizentic/report.* .kaizentic/repairs .kaizentic/repairs.json spec.clarifications.md

step "1. The agent's own unit tests: all green"
KAIZENTIC_ADAPTER=checker.py python -m pytest -q -p no:cacheprovider -p kaizentic.pytest_plugin baseline_tests

step "2. Kaizentic: split the ordinance into clauses"
kaizentic split

step "3. Check the checker against the ordinance (properties + spec mutation)"
kaizentic all || true   # exits 1 while a clause is violated (Jidoka)

step "4. A human answers the ambiguous clause"
kaizentic decide A-3.1 --keep 1 --note "Corner lots add 10 percentage points to the coverage limit (R1: 50% -> 60%)."

if [[ "${1:-}" == "--no-llm" ]]; then exit 0; fi

step "5. Repair loop: the coding model fixes every violated clause, with no regressions"
kaizentic repair

step "6. Re-check"
kaizentic all || true   # exits 1 while a clause is violated (Jidoka)
echo; echo "Report: .kaizentic/report.md   Fix diffs: .kaizentic/repairs/"

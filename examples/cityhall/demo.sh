#!/usr/bin/env bash
# Intent CI — City Hall showcase. Run from examples/cityhall.
#   ./demo.sh            full demo (steps 4 needs ANTHROPIC_API_KEY, or INTENTCI_PROVIDER=replay)
#   ./demo.sh --no-llm   stop before the repair step
set -euo pipefail
cd "$(dirname "$0")"
step() { printf "\n\033[1;34m== %s\033[0m\n" "$*"; }

# reset to the agent-built checker and a clean state
cp checker.agent.py checker.py
rm -rf .intentci/runs .intentci/verdicts.json .intentci/inbox.json .intentci/decisions.json \
       .intentci/coverage.json .intentci/report.* .intentci/repairs .intentci/repairs.json spec.clarifications.md

step "1. The agent's own unit tests: all green"
INTENTCI_ADAPTER=checker.py python -m pytest -q -p no:cacheprovider -p intentci.pytest_plugin baseline_tests

step "2. Intent CI: split the ordinance into clauses"
intentci split

step "3. Check the checker against the ordinance (properties + spec mutation)"
intentci all

step "4. A human answers the ambiguous clause"
intentci decide A-3.1 --keep 1 --note "Corner lots add 10 percentage points to the coverage limit (R1: 50% -> 60%)."

if [[ "${1:-}" == "--no-llm" ]]; then exit 0; fi

step "5. Repair loop: the coding model fixes every violated clause, with no regressions"
intentci repair

step "6. Re-check"
intentci all
echo; echo "Report: .intentci/report.md   Fix diffs: .intentci/repairs/"

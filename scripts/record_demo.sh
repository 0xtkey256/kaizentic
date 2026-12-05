#!/usr/bin/env bash
# 18:45 freeze check: everything in the video and the README, from a fresh clone, with no model calls.
#
#   scripts/record_demo.sh [REPO] [DEST]
#     REPO  what to clone (default: https://github.com/0xtkey256/kaizentic; a local path works too)
#     DEST  where (default: a new temp folder)
#
# Model calls are replayed from the committed cache (KAIZENTIC_PROVIDER=replay); any request that was
# never recorded fails loudly instead of reaching a model. Network is used only by git clone and pip.
set -euo pipefail
REPO="${1:-https://github.com/0xtkey256/kaizentic}"
DEST="${2:-$(mktemp -d)/kaizentic}"
export KAIZENTIC_PROVIDER=replay
step() { printf "\n\033[1;34m== %s\033[0m\n" "$*"; }
fail() { printf "\033[1;31mFAIL: %s\033[0m\n" "$*"; exit 1; }

step "fresh clone -> $DEST"
git clone -q --depth 1 "$REPO" "$DEST"
cd "$DEST"
if command -v uv >/dev/null; then
  uv venv -q -p "${PYTHON:-3.12}" .venv && uv pip install -q -p .venv/bin/python -e ".[semver-example]"
else
  PY="${PYTHON:-$(command -v python3.13 || command -v python3.12 || command -v python3.11 || echo python3)}"
  "$PY" -c 'import sys; assert sys.version_info >= (3, 11), sys.version' || fail "needs Python 3.11+ (set PYTHON=...)"
  "$PY" -m venv .venv
  .venv/bin/pip install -q -U pip >/dev/null
  .venv/bin/pip install -q -e ".[semver-example]" >/dev/null
fi
# shellcheck disable=SC1091
. .venv/bin/activate

step "offline tests"
python -m pytest -q tests

step "City Hall, full demo (replay): agent tests green -> line stopped -> human decides -> repair -> running"
(cd examples/cityhall && ./demo.sh)
python - <<'EOF' || fail "City Hall should end with every clause holding"
import json; s = json.load(open("examples/cityhall/.kaizentic/report.json"))["summary"]
print(s); assert s["violated"] == 0 and s["disputed"] == 0
EOF

step "Kaizentic checks Kaizentic (dogfood, same as CI)"
(cd dogfood && kaizentic all) || fail "dogfood: a clause of SPEC.md is violated"

step "Green but Wrong, both ordinances, re-scored offline from the recorded model output"
python scripts/green_but_wrong.py > /dev/null
python scripts/green_but_wrong.py --example examples/cityhall2 --name green-but-wrong-ii \
  --clarification "None needed; follow the ordinance exactly." --keep "" > /dev/null
python scripts/green_but_wrong.py --name green-but-unasked --clarification "None needed; follow the ordinance exactly." \
  --note @findings/green-but-unasked/note.md > /dev/null
python scripts/factory_before_after.py --name green-but-unasked > /dev/null   # bare agents vs the factory
git diff --stat --exit-code -- findings/ || fail "findings changed when re-scored: README numbers are stale"
grep -h '^\*\*' findings/green-but-*.md

step "camera state"
(cd examples/cityhall && cp checker.agent.py checker.py \
  && rm -rf .kaizentic/decisions.json .kaizentic/kaizen.jsonl .kaizentic/repairs .kaizentic/repairs.json \
            .kaizentic/backup .kaizentic/hook_state.json .kaizentic/hook_snapshot spec.clarifications.md && { kaizentic check > /dev/null || true; })
cat <<EOF

Freeze check passed in $DEST.

Shot list (90 s), the one-story version (PITCH.md has the words and the click-by-click checklist).
Everything is on the website, https://0xtkey256.github.io/kaizentic/ : no terminal, no model calls on camera.
  0:00   landing page: "AI coding agents pass their own tests and still build the wrong thing."
  0:12   the 4 example cards: spec says "increased by 10%" -> the agent built x1.1, its 32 tests green
         -> Kaizentic asked -> the agent fixed it
  0:27   Live demo: the board on Haiku 5.5 run 1, "1 question for you"
  0:40   click "Choose 1" (+10 points): Failing, with the failing example
  0:52   click "Replay the agent's fix": Passing, the code change shown
  1:02   landing page numbers: 7/12 on their own -> 12/12 through Kaizentic, 0 regressions
  1:12   "The factory" (Johnny's dashboard): how we built it, one sentence
  1:22   GitHub: Claude Code hook + GitHub Action; "Your spec is the source of truth; Kaizentic makes the agent prove it."
Between takes: "Start over" on the board. Live on your own code: kaizentic andon (scripts/agent_demo.sh sets up a project).
EOF

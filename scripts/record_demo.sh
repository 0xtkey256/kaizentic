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

Shot list (under 90 s): Johnny 0:00-0:25, Taiki 0:25-1:15 (PITCH.md has the words and the checklist).
No terminal, no model calls on camera.
  0:00   Johnny on https://kaizentic.vercel.app/ : the factory tunes per job; Opus for coding, local Qwen offline;
         "We built our product, Kaizentic, with it."
  0:25   Taiki on https://0xtkey256.github.io/kaizentic/board/?run=haiku-5-5-1 : "Our product is Kaizentic: it checks
         that code written by AI agents does what your spec says." Haiku's own tests 32/32 green
  0:37   the open sentence ("MUST be increased by 10%"): three checks disagree, so Kaizentic asks
  0:53   click "Choose 1" (+10 points): Failing, with the failing example; the agent can't say done
  1:01   click "Replay the agent's fix": Passing
  1:06   "12 agents: 5 guessed wrong, 4 with every test green. Through Kaizentic: 12 of 12."
Between takes: "Start over" on the board. Live on your own code: kaizentic andon (scripts/agent_demo.sh sets up a project).
EOF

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

Shot list (90 s), with a real model-written checker (claude-haiku-5-5, findings/green-but-unasked):
  setup  scripts/agent_demo.sh ~/kaizentic-agent-demo
         cd ~/kaizentic-agent-demo && kaizentic andon       # opens the board with its key (needed to click)
  0:00   cd ~/kaizentic-agent-demo && claude
         "Finish the permit checker for ordinance.md and make sure its unit tests pass."
         -> its own tests: 32 passed. "Done." Kaizentic lets it stop, but the board shows Andon (amber A-3.1):
            "increased by 10%": +10 points or x1.1? The agent picked x1.1 without asking anyone.
  0:12   the human answers on camera: on the board, A-3.1 "which one did you mean?" -> click "Choose 1"
         (+10 points). The board saves it and re-checks by itself: FAILING, A-3.1 turns red with the failing
         example ("coverage exactly 60% must be within the raised limit"). The answer is now a permanent
         check, and the agent's checker violates it. (CLI instead: kaizentic decide A-3.1 --keep 1 --note ...)
  0:20   tell the agent: "The city answered the open question in Article 3. Finish the job."
         -> the agent fixes checker.py and its own test that encoded x1.1 (rehearsal: 53 s). If it tries to
            stop first, the Stop hook blocks with the counterexample. Lamp red -> green; the Kaizen log
            shows the fix diff (the board's centre panel follows it). (Rehearsal, turn 1: the agent ran Kaizentic itself and asked the human
            "+10 points or x1.1?" instead of guessing.)
  0:47   README, before / after: 12 bare agents, no clarification: 7/12 follow the ordinance, 4 wrong ones
         green on their own tests. Through Kaizentic (one human answer + repair): 12/12, 0 regressions,
         and the agents' own tests would have rejected the correct fix (findings/green-but-unasked-factory.md)
  1:02   another team's repo, only with their yes: kaizentic init -> doctor -> formalize -> check
  1:18   TRACTION.md, the install line, and the README badge (Kaizentic checks Kaizentic)
EOF

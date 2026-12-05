#!/usr/bin/env bash
# Add coding agents from other companies to the board's menu: 4 runs each, the study's exact prompt, no clarification
# (same as findings/green-but-unasked), then Kaizentic's re-check and repair, then the website snapshots.
#
#   scripts/add_models.sh [MODEL ...]     OpenRouter model IDs; default: one each from OpenAI, Google, DeepSeek, Meta
#
# Needs OPENAI_API_KEY: an OpenRouter key (or any OpenAI-compatible key plus OPENAI_BASE_URL), in .env or the shell.
# .env is git-ignored; the key is never printed or written anywhere else. Repairs use Kaizentic's default provider.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -f .env ]; then set -a; . ./.env; set +a; fi
: "${OPENAI_API_KEY:?put OPENAI_API_KEY=<your OpenRouter key> in .env (git-ignored)}"
export OPENAI_BASE_URL="${OPENAI_BASE_URL:-https://openrouter.ai/api/v1}"
# shellcheck disable=SC1091
. .venv/bin/activate
MODELS=("$@")
[ ${#MODELS[@]} -gt 0 ] || MODELS=(openai/gpt-5.5 google/gemini-4-neon deepseek/deepseek-v4-pro meta-llama/llama-4-maverick)
slug() { python3 -c 'import re,sys; m=sys.argv[1].lower().split("/")[-1].split(":")[0]; print(re.sub(r"[^a-z0-9.\-]+","-",m).strip("-")[:30])' "$1"; }
LOGS="$(mktemp -d)"

echo "generating 4 runs each, in parallel: ${MODELS[*]}"
for m in "${MODELS[@]}"; do
  ( KAIZENTIC_PROVIDER=openai python scripts/green_but_wrong.py --models "$m" --per-model 4 \
      --name "green-but-unasked-$(slug "$m")" --clarification "None needed; follow the ordinance exactly." \
      > "$LOGS/$(slug "$m").log" 2>&1 && echo "  done: $m" || echo "  FAILED: $m (log: $LOGS/$(slug "$m").log)" ) &
done
wait

for m in "${MODELS[@]}"; do
  n="green-but-unasked-$(slug "$m")"
  [ -f "findings/$n/results.json" ] || { echo "skip $m: no results"; continue; }
  grep -h '^\*\*' "findings/$n.md" || true
  if env -u KAIZENTIC_PROVIDER python scripts/factory_before_after.py --name "$n" > "$LOGS/$n-factory.log" 2>&1; then
    python scripts/build_site.py --only "$n" || echo "  site build failed for $m"
  else
    echo "  re-check failed for $m (log: $LOGS/$n-factory.log)"
  fi
done
echo "logs: $LOGS"

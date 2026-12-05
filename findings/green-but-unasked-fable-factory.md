# Before / after the factory (green-but-unasked-fable)

The same 4 model-written checkers as [green-but-unasked-fable.md](green-but-unasked-fable.md). **Before**: what the bare agent shipped. **After**: the factory: the human's Andon answer ("A-3.1: Corner lots add 10 percentage points to the coverage limit (R1: 50% -> 60%).") plus Kaizentic's repair loop on every violated clause (a fix is accepted only if no passing property breaks), then a full re-check.

Reproduce offline: `KAIZENTIC_PROVIDER=replay python scripts/factory_before_after.py --name green-but-unasked-fable`

**Bare agents: 4 of 4 checkers follow the ordinance as the city decided it (0 of the others are green on their own tests). Through the factory: 4 of 4, with 0 regressions.**

| Run | Bare agent: own tests | Bare agent: violated clauses | Factory: repair | After: violated clauses | Own tests on the fixed code |
| --- | --- | --- | --- | --- | --- |
| fable-5-2-1 | 72/72 ✅ | — | not needed | — | 72/72 |
| fable-5-2-2 | 70/70 ✅ | — | not needed | — | 70/70 |
| fable-5-2-3 | 78/78 ✅ | — | not needed | — | 78/78 |
| fable-5-2-4 | 79/79 ✅ | — | not needed | — | 79/79 |

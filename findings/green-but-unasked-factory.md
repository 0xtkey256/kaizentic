# Before / after the factory (green-but-unasked)

The same 12 model-written checkers as [green-but-unasked.md](green-but-unasked.md). **Before**: what the bare agent shipped. **After**: the factory: the human's Andon answer ("A-3.1: Corner lots add 10 percentage points to the coverage limit (R1: 50% -> 60%).") plus Kaizentic's repair loop on every violated clause (a fix is accepted only if no passing property breaks), then a full re-check.

Reproduce offline: `KAIZENTIC_PROVIDER=replay python scripts/factory_before_after.py --name green-but-unasked`

**Bare agents: 7 of 12 checkers follow the ordinance as the city decided it (4 of the others are green on their own tests). Through the factory: 12 of 12, with 0 regressions.**

| Run | Bare agent: own tests | Bare agent: violated clauses | Factory: repair | After: violated clauses | Own tests on the fixed code |
| --- | --- | --- | --- | --- | --- |
| haiku-5-5-1 | 32/32 ✅ | A-3.1 | A-3.1 fixed in 1 round(s) ([diff](green-but-unasked/after/haiku-5-5-1/fix.diff)) | — | 30/32 |
| haiku-5-5-2 | 31/31 ✅ | A-3.1 | A-3.1 fixed in 1 round(s) ([diff](green-but-unasked/after/haiku-5-5-2/fix.diff)) | — | 28/31 |
| haiku-5-5-3 | 49/49 ✅ | A-3.1 | A-3.1 fixed in 1 round(s) ([diff](green-but-unasked/after/haiku-5-5-3/fix.diff)) | — | 46/49 |
| haiku-5-5-4 | 43/43 ✅ | A-3.1 | A-3.1 fixed in 1 round(s) ([diff](green-but-unasked/after/haiku-5-5-4/fix.diff)) | — | 39/43 |
| sonnet-5-5-1 | 13/13 ✅ | — | not needed | — | 13/13 |
| sonnet-5-5-2 | 9/10 ❌ | — | not needed | — | 9/10 |
| sonnet-5-5-3 | 9/10 ❌ | — | not needed | — | 9/10 |
| sonnet-5-5-4 | 12/12 ✅ | — | not needed | — | 12/12 |
| opus-5-5-1 | 24/24 ✅ | — | not needed | — | 24/24 |
| opus-5-5-2 | 26/27 ❌ | A-3.1 | A-3.1 fixed in 1 round(s) ([diff](green-but-unasked/after/opus-5-5-2/fix.diff)) | — | 23/27 |
| opus-5-5-3 | 37/37 ✅ | — | not needed | — | 37/37 |
| opus-5-5-4 | 44/44 ✅ | — | not needed | — | 44/44 |

After the fix, the bare agents' own tests fail in 5 of 5 repaired checkers (haiku-5-5-1, haiku-5-5-2, haiku-5-5-3, haiku-5-5-4, opus-5-5-2): those tests encode the reading the city rejected, so the agent's own CI would have blocked the correct code.

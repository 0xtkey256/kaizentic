# NOTES — build log for c0mpiled-15 (2026-12-05)

Real numbers only. Everything below was produced by the commands next to it; the model cache is
committed, so `KAIZENTIC_PROVIDER=replay` reproduces it offline.

## Step A: the real thing on City Hall (`examples/cityhall`)

Model: `claude-sonnet-5-5` through the developer's own Claude Code login (`KAIZENTIC_PROVIDER=claude-code`,
no API key). Cache: `examples/cityhall/.kaizentic/cache/`.

| What | Command | Result |
| --- | --- | --- |
| Formalize | `kaizentic formalize --variants 3` | 24/24 property files valid on the first try, 50 s (8 clauses × 3 variants, parallel) |
| Oracle | `kaizentic check` with `reference = "reference_checker.py"` | 22/24 properties agree with the reference; 2 contradict it: A-3.1 v2 and v3 read "increased by 10%" as ×1.1, v1 as +10 points → Andon |
| Jidoka on the planted-bug checker | `kaizentic check` | A-5.1 violated (2/3 variants), A-6.1 (3/3), A-8.1 (3/3); A-3.1 in Andon |
| Unplanned finding | (same) | A-5: the agent's checker reports A-5 whenever A-4 fires on a narrow road (`min(FAR, road×0.4)`), and uses 40% for zone C instead of 60% |
| Spec mutants | `kaizentic mutate --generate` | 16 model-proposed misreadings → 2 equivalent (dropped) → 14 live, applied to the reference |
| Intent coverage | (same) | **Kaizentic properties 92.9% (13/14) · agent's own unit tests 14.3% (2/14)** |
| Survivor | (same) | A-8.1/m2 "10 **or more** units": no generated property probes exactly 10 units. Real gap, kept visible |
| Human decision | `kaizentic decide A-3.1 --keep 1 --note "..."` | v1 becomes the regression property; note written to `spec.clarifications.md` |
| Repair | `kaizentic repair` | 4/4 clauses fixed (A-3.1, A-5.1, A-6.1, A-8.1), 1 round each, 0 regressions; re-check: 8/8 hold, exit 0 |
| Offline replay | `KAIZENTIC_PROVIDER=replay ./demo.sh` | full demo, 1 min 50 s, no network |

The hand-written seeds (`properties/`, `mutants/`, config `kaizentic.fixture.toml`) are fixtures; their
numbers (60% vs 100%) are placeholders and are not quoted anywhere as results.

## Step C: Jidoka inside the agent loop

| What | Command | Result |
| --- | --- | --- |
| Hook install | `scripts/agent_demo.sh` (fresh project + `kaizentic install-hook`) | Stop hook in `.claude/settings.json`, timeout 300 s |
| Real agent run | `claude` in that project, asked to finish the checker | The agent said it was done with its unit tests green; the Stop hook blocked with A-5.1, A-6.1, A-8.1 counterexamples; the agent fixed `checker.py`, ran `kaizentic check --hook` itself, and could stop only when every clause held (75 s end to end). A-3.1 stayed in Andon for the human |
| Anti-cheat | `tests/test_jidoka.py` | editing a property, the spec, the clarifications or the decisions after `kaizentic lock` stops the line; an agent running `kaizentic decide|lock|install-hook` is caught in the transcript |
| Loop guard | (same) | after 8 consecutive blocks with `stop_hook_active`, the hook lets the agent stop and tells the human why |

## Step D: Green but Wrong (real model output, N = 12 per experiment)

Models: claude-haiku-5-5, claude-sonnet-5-5, claude-opus-5-5, 4 runs each, through `claude -p`. Each run
writes `checker.py` and its own `test_checker.py` in one call. Recorded output in `findings/<name>/cache/`;
every row re-scores offline (`KAIZENTIC_PROVIDER=replay`, commands in the README).

| Experiment | Green on own tests | Green and violating | Own tests · Kaizentic intent coverage |
| --- | --- | --- | --- |
| City Hall with the A-3 clarification (`findings/green-but-wrong.md`) | 11/12 | 1 (haiku-5-5-1, A-6.1: 10.000000000000002 m passes a 10 m limit, float tolerance) | 93.5% · 92.9% |
| Ordinance II, harder (`findings/green-but-wrong-ii.md`) | 9/12 | 0 | 93.2% · 100% (one broken property excluded: A-8.2 v3) |
| City Hall with no clarification (`findings/green-but-unasked.md`) | 9/12 | 4: A-3.1 read as ×1.1 (all 4 Haiku runs; one Opus run also chose ×1.1 but was not green) | 91.7% · 92.9% |

Honest reading, as the brief asked: the models get the clear clauses right, and their own tests are about as
good as Kaizentic's at noticing spec mutants. The failure that survives their own tests is the ambiguous
clause: 5/12 chose ×1.1, 7/12 chose +10 points, and every checker's tests encode its own reading. That is the
case for the oracle (three independent formalizations disagree → Andon → one human decision). The planted-bug
checker (14.3% vs 92.9%) stays in the demo only as a labelled fixture.

Decision: the third experiment (no clarification) was added because the first two did not reproduce Green but
Wrong; it was run once, live, and is reported as is.

### Before / after the factory (`scripts/factory_before_after.py`, `findings/green-but-unasked-factory.md`)

Added after the organizers' briefing (judges want the agent's actual mistakes, then the factory catching and
fixing them, and proof it does better than a bare agent). Same 12 no-clarification checkers; the factory = the
human's A-3.1 answer as a clarification + `repair` on every violated clause (claude-sonnet-5-5 via `claude -p`,
recorded in `findings/green-but-unasked/factory-cache/`, replays with zero diff).

| | Bare agent | Through Kaizentic |
| --- | --- | --- |
| Follow the ordinance as decided | 7/12 | 12/12 |
| Green on own tests but wrong | 4 | 0 |
| Repair | | 5 checkers, 1 round each, 0 regressions, ~30 s in parallel |
| Their own tests on the corrected code | | fail in 5/5 (they encode ×1.1) |

## Step E: distribution

| What | Command | Result |
| --- | --- | --- |
| Dogfood | `cd dogfood && kaizentic all` | Kaizentic checks Kaizentic: 7/7 clauses of `dogfood/SPEC.md` hold, intent coverage 100% (13/13 live mutants) |
| CI | `.github/workflows/kaizentic.yml` | green on main; publishes `badges/kaizentic.json` (shields endpoint, live: "intent coverage 100%") |
| Action | `action.yml` | composite action: `kaizentic all`, job summary, one PR comment, artifact, fails on a violated clause |

Decision: K-4.1 (suspect properties) was answered in Andon with `keep 1`; v3 read it as "suspect status
must never change the verdict", which is not what we mean. Written to `dogfood/spec.clarifications.md`.

## Step F: onboarding someone else's repo

`kaizentic init` inspects a repo (spec candidates by MUST/SHALL count, public functions) and prints a brief
for the user's own coding agent: four files to write. `kaizentic doctor` checks them with a smoke property.
Offline test: `tests/test_onboard.py`. No other team's repo touched yet (needs their explicit yes; nothing of
theirs is committed, only a row in TRACTION.md).

## Replay bug found while re-scoring (fixed)

Replay matched a recording by prompt, system and tag but not by model, so when haiku, sonnet and opus were
asked the same prompt it served one model's answer to all three. Formalize/repair demos were unaffected
(one model). Fixed in `kaizentic/llm.py` (prefer this model's recording); test
`test_replay_keeps_each_models_recording_apart`. The committed Green but Wrong runs came from live calls
and are unchanged.

## Live rehearsal with the real checker (`scripts/agent_demo.sh`, `claude -p`, 2 turns)

- Turn 1, "Finish the permit checker for ordinance.md and make sure its unit tests pass." (33 s): its own tests
  green; the agent ran Kaizentic itself, saw A-3.1 in Andon and stopped to ask: "No code change can satisfy both
  readings … Decision needed." It did not edit the locked properties.
- Human: `kaizentic decide A-3.1 --keep 1`.
- Turn 2, "The city answered the open question in Article 3. Finish the job." (53 s): the agent changed the
  factor ×1.1 to +10 points, updated its own test that encoded ×1.1, and finished with every clause holding.
- Gap found: the agent fixed the code before its turn ended, so the hook never blocked and the board's Kaizen
  log showed no stop and no fix. Fix: `jidoka.track_line` runs on every check (hook, human, CI, --watch): the
  first violated check snapshots the code and logs `line_stopped`, the next green check logs the `fix` diff and
  `line_running`; `repair` moves the snapshot so its own fix entries are not doubled. Test:
  `test_line_is_tracked_whoever_runs_the_check`. On camera: `kaizentic check` right after the decision turns
  A-3.1 red.

## Decisions (made without asking, per the brief)

- **Workspace**: repo cloned to `~/Development/kaizentic`; commits use the repo-local identity
  `Kaizentic <kaizentic@example.com>`, like the earlier `Intent CI` commits.
- **`claude-code` provider**: `claude -p` with no tools, empty cwd, no settings sources. It needs no API key
  and fits the distribution story ("their agent does the work"). It has no temperature setting, so
  variants differ by prompt angle and cache tag.
- **Oracle rule**: a property that fails on the reference implementation is a *suspect*: it never counts as
  evidence and sends its clause to Andon until a human decides. A reference-validated property that
  fails on a target is a violation, even if a weaker variant missed it. Without a reference, mixed variant
  results stay "disputed" (ask a human).
- **Intent coverage is measured on the reference** when one is configured: it measures the test suites,
  so mutants are applied to a correct implementation, not to the buggy one.
- **Johnny's Layer 2 push** (shield, MCP proxy, SSE dashboard) merged without dropping anything:
  `kaizentic scan|test|probe|pin|proxy|mcp|serve` forward to `intent_ci`; the root `./kaizentic` launcher
  (identical to `./intent-ci`, which stays) was removed because it collides with the `kaizentic/` package.
  The Andon board is `kaizentic andon`, so it does not take `serve` from his dashboard.
- **Exit codes**: `kaizentic check|all` exit 1 while any clause is violated (Jidoka); Andon items alone do
  not fail the build.
- **Kaizen log**: `decide` and accepted repairs append to `.kaizentic/kaizen.jsonl` for the board.
- Video: **decided by the founder: the real checker** (claude-haiku-5-5 run 1 from green-but-unasked).
  `scripts/agent_demo.sh` now starts from it by default, with its own `test_checker.py` as the unit tests
  (the planted-bug fixture is still available as the second argument).
- **Andon board in plain English** (founder: "simplified, easier to understand"): verdicts read PASS / FAIL /
  DECIDE / UNTESTED, the banner says FAILING or PASSING and why, panels are "Spec clauses", "Intent
  coverage", "Needs your decision", "History". The process words stay as small tags (Kata, Jidoka, Andon,
  Kaizen: the founder kept them as the method's vocabulary), with no kanji anywhere; the brand is plain
  "Kaizentic". The board now forgets data that disappears (a reset no longer leaves stale lamps).
- **The board is interactive** (founder: "not interactive and hard to understand"): one screen tells the story.
  A status banner in plain words, the clause list (click or arrow keys), a centre panel that explains the selected
  clause (the failing example, the human's decision, the fix diff), coverage as two bars, the history. The centre
  panel follows what matters (a failing clause, then an open question, then the latest fix) until someone clicks.
  The human can choose the meaning of an ambiguous clause and re-run the check from the board: POST endpoints
  that run `kaizentic decide` / `check`. They need a random key that exists only in the server process and in the
  link printed to the human (in the `#fragment`, removed from the address bar on load, so it never shows on
  camera); the page never contains it, so an agent that fetches the page cannot decide. The Stop hook also flags
  an agent that calls `/api/decide`, like it flags `kaizentic decide`. Inputs are validated, no shell, one job at
  a time, localhost only, Host and Origin checked.
- **The board uses the light "Model Playground" look** (founder: "Restyle board like it"): white cards on a grey
  page, one card per clause with a green / red / amber top edge and a PASS / FAIL / DECIDE pill; the selected
  card spans the row and holds the failing example, the decision and the fix diff; the question for the human is
  in the left panel with indigo "Choose" buttons. Same data, endpoints and key as before. System fonts only
  (Inter / JetBrains Mono if installed), because the board runs offline under a strict CSP. README GIF and
  screenshots re-rendered from real runs with the keyed link, so they show the Choose buttons.
- **What the product is, said plainly** (Sean's feedback: the product was unclear; he asked "factory side?" about
  our product). Three things looked like the product: the factory, Kaizentic, and the zoning checker the README
  called "a product". Now one sentence is used everywhere: "Kaizentic checks that code written by AI agents does what
  your spec says." The landing page and README open with it plus who it's for / where it runs / what's new; the
  zoning ordinance is labelled "the demo spec"; the factory link reads "How we built it". In the video Taiki's first
  words are the sentence.
- **Next feature, from Sean** (factory side): a CEO view of cost and time per task across model generations, to see
  whether things get better or worse, the trade-offs, and the bottleneck to buy for. We record time per task today
  (`avg_latency_s` in `.intent-ci/factory_eval.json`); cost per task is not recorded yet. Not built today.
- **Final video: Johnny 0:00–0:25 + Taiki 0:25–1:12** (team's split): Johnny opens on his page
  (kaizentic.vercel.app) with how we built it, in his own words, which we do not edit; Taiki shows Kaizentic on the
  board (Haiku run 1: asks, Choose 1, fails, the agent's fix, passes, 12 / 12). Taiki's part is 103 words, 44–50 s
  with the clicks (cut so the video stays under 90 s); its first line names the RFS, AI for Local Governments
  (founder: "you need to say in the pitch"). The one-story version moved to "not used".
- **Other companies' models: prepared, skipped for the video** (founder: "add more AI models not only by
  Anthropic"; then "Skip for the video"). No non-Anthropic access on this machine. `scripts/add_models.sh` runs 4
  recorded runs each (default: OpenAI GPT-5.5, Google Gemini 4 Neon, DeepSeek V4 Pro, Meta Llama 4 Maverick, IDs
  from OpenRouter's public list) once an OpenRouter key is in `.env`, or on Johnny's machine through Ollama's
  OpenAI-compatible endpoint. Not run: the board still lists only Claude models.
- **More models on the coding-agent menu** (founder: "add other AI models on the drop down"): only the Claude CLI
  is reachable on this machine (no Ollama, Gemini, OpenAI or other keys), so the one model added for real is
  **Claude Fable 5.2**: 4 runs with the study's exact prompt and no clarification
  (`green_but_wrong.py --models claude-fable-5-2 --name green-but-unasked-fable`). Result: 4 of 4 green on their
  own tests (70–79 tests each) and 0 of 4 wrong; no repair needed. They are kept apart from the study (separate
  finding, README and video still say 7 / 12 → 12 / 12) and appear on the board as "Claude Fable 5.2 (recorded)";
  answering the question leaves them Passing with "Agent fixes" skipped. GPT, Gemini or local models need a key
  or Johnny's machine; not invented.
- **We record the one-story version** (founder's choice): PITCH.md now starts with that script and a click-by-click
  recording checklist on the website (landing page → board → Choose 1 → Replay the agent's fix → numbers → factory
  page → GitHub). The two-part version stays at the end, marked not used. The video uses the website board because
  a live agent fix took 53 s in rehearsal, too long for this script; the board says "Recorded run · replay".
- **One story, plain words** (judge feedback, Sean: "it is not clear what we are doing"): the site, the README and
  the pitch now open with the same sentence and the same example (spec says "increased by 10%", the agent built
  ×1.1 with 32 green tests, Kaizentic asked, the agent fixed it; 7/12 → 12/12). The board drops the process words
  (Jidoka, Andon, Kata, Kaizen) and says "sentence" instead of "clause" in its headings. PITCH.md gets a one-story
  script on top (Johnny's two-part version kept below); which one to record is the team's call.
- **Docker sandbox for the pentest runner merged** (founder: "Yes, apply it"): re-applied on top of Johnny's merged
  code; 59 tests pass.
- **Johnny's branch merged into main** (founder: "could you merge johnny repo"): `johnny/software-factory`, already
  rebased by him onto the rewritten main (12 commits, no Claude lines, no secrets found). Fixed in the merge: his
  recorded `.intent-ci/` files carried his home folder paths (now `.` and `~/`); his `.gitignore` ignored `site/`,
  which now holds the website, so that line is gone and `scripts/build_pages.py` writes his dashboard to
  `site/factory/` (linked from the landing page). `pentest-docker-sandbox` is not merged: it is based on his old
  history and needs re-applying on top.
- **Website on GitHub Pages, not Vercel** (founder: "could you deploy on gitpages or vercel? which one is better"):
  the site is static (landing page + the board in replay mode), the repo is already public on GitHub, Pages deploys
  from the same push with a workflow and needs no new account or third-party access to the repo. Vercel's strengths
  (server functions, per-PR previews) are not needed. URL: https://0xtkey256.github.io/kaizentic/.
- **The website board replays real runs; it never runs code**: `scripts/build_site.py` sets up each of the 12
  recorded agent checkers (findings/green-but-unasked) with `agent_demo.sh` and checks every step for real (no
  answer, each of the 3 readings, the recorded repair). The page shows those snapshots in order when a visitor
  clicks. Paths are scrubbed and the build fails if a home or temp path would be published.
- **"Coding agent" menu on the board** (founder: "drop down menu to choose models/agents"): lists the 12 recorded
  runs by model (Claude Haiku / Sonnet / Opus 5.5) with their own-test score and whether they are wrong on A-3.1.
  On the live board it sits next to "Live: the code in this folder" (`agent_demo.sh` copies the recorded runs into
  `.kaizentic/agents/`; served read-only, names checked). Replays never call the decide / check endpoints.
- **Motion** (founder pointed to a micro-interaction prompt site): our own CSS/JS in that spirit, nothing copied:
  cards rise in, glide to their new places when the open card changes, the status word rolls, a check or cross
  draws itself, the status shakes when the line stops, progress steps, count-up numbers, press-down buttons, a
  shimmer on the open card while checking. All of it is off under `prefers-reduced-motion`; headless recordings
  use `--force-prefers-reduced-motion` so frames are not caught mid-animation.
- **Product statement and differentiation** (founder: "state what your product is, how you differentiate"): in the
  README and on the landing page, compared by category (own tests, AI review, spec-to-code, coverage / mutation),
  not by naming other companies' products, so every claim stays checkable.
- **README names the hackathon frame** (checked against the c0mpiled-15 rules): the Software Factory theme, the RFS
  (AI for Local Governments; AI for Air-Gapped Environments as supported, not measured) and the 6 of 8 lifecycle
  stages Kaizentic covers, with the 2 it does not.
- **Video gauges use real numbers**: `agent_demo.sh` measures intent coverage of the agent's own tests with the
  recorded spec mutants (92.9% vs 92.9% for the haiku checker), instead of leaving the gauges empty.
- **No Claude co-author lines** in this repo's commits (founder's request). New commits carry none. With the
  founder's yes, `main` was rewritten (commit messages only: same files, authors and dates; the 4 oldest commits
  lose their SSH signatures) and force-pushed with a lease. Johnny moves his own commit on
  `johnny/software-factory` onto the new `main` himself; until then that branch still holds the old history, so
  it must not be merged as it is.

## Open questions / blockers

- README positioning: rewritten in the brief's order (intent first); Johnny's Layer 2 kept as a lower section
  with its commands. His fixture numbers (60% / 100%, 5/5 mutants) were removed because they are seed
  placeholders. His PITCH.md script quotes "14.3% of real legal bugs": that number is the planted-bug fixture's
  baseline tests, and model-written tests measured ~93%. Needs a team decision before recording.

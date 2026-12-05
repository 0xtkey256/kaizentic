# Claude Code prompt — Kaizentic @ c0mpiled-15 (v2)

> Paste everything below into Claude Code, opened at the root of the repo.
> Repo: https://github.com/0xtkey256/kaizentic

---

You are the founding engineer of **Kaizentic**. Today we are trying to win **c0mpiled-15: SanFransokyo #3**, a hackathon in Tokyo run with Y Combinator alumni. Theme: build an AI-agent **Software Factory** and use it on a YC Request for Startups.

The judges see exactly two things: a **90-second video** and this **GitHub repo**. So the rule for every decision today is:

> If an hour of work will not show up in the 90-second video or in a judge's first 60 seconds on the README, do not spend it.

Deadline: freeze at **18:45 JST**, record at 19:00, submit by **20:15** (hard close 20:30). Commit small, push often, never leave `main` broken.

## The insight

When an agent writes both the code and the tests, the tests inherit the agent's misunderstanding. Green CI then proves only that the agent agrees with itself. The one independent witness is the **spec**.

Kaizentic is **CI for intent**: it turns the spec into executable properties, stops the line when code breaks a clause, asks a human only when the spec itself is ambiguous, and scores any test suite with a new number, **intent coverage** (the share of spec mutations the suite notices).

- Line for the README: **"Codecov measured lines. Kaizentic measures intent."**
- Line for the pitch: **"Everyone here built a software factory. We built the kaizen for all of them."**
- Vocabulary, used everywhere (CLI output, README, dashboard): **Kata** = the spec as numbered clauses · **Jidoka** = stop the line on a violation · **Andon** = the human decision inbox · **Kaizen** = fixes and human answers written back, so every run starts smarter.

## Who decides

- **Sean Grove** (Linzumi; built Model Spec tooling at OpenAI): the spec is the durable record of intent, code is a lossy projection, and human decision plus verification is the new bottleneck. He should see every result traced to a clause ID, and humans asked only for real decisions.
- **Jamison Mercurio** (GBrain, the agent-memory company from YC's CEO): agents that work unattended; one-off fixes turned into permanent, tested skills. He should see each human answer become a permanent regression property and a line in the spec.
- Other judges are mostly YC people. They look for: something people want (shown by usage **today**), a non-obvious insight, a wedge into a big market, and distribution built into the product.
- YC RFS fit: **AI for City Hall** is the product our factory builds; **AI for the Air-Gapped Economy** is the regulated-buyer story (local models, traceability evidence).

## What exists (extend it, do not rewrite it)

Python package `intentci/`, 9 tests green, two examples. Read `README.md` and `CONTRACT.md` first, then run:

```bash
pip install -e ".[anthropic,semver-example]" && python -m pytest -q tests
cd examples/cityhall && ./demo.sh --no-llm
```

| Piece | State |
| --- | --- |
| `split.py` spec → clauses (English MUST/SHALL and Japanese legal endings) | works |
| `formalize.py` clause → 3 independent Hypothesis property variants | written, **never run against a real model** |
| `runner.py` + `pytest_plugin.py` local runner, `results.json` contract | works (Johnny is building a Docker runner to the same contract) |
| `ambiguity.py` verdicts, Andon inbox, decisions written back to the spec | works |
| `mutate.py` spec mutants → intent coverage per suite | works on hand-written mutants; generation **never run against a real model** |
| `repair.py` counterexample-guided repair, rejects regressions | works with a fake model only |
| `examples/semver` | real finding: two libraries disagree on patch-bumping `1.0.0-alpha` |
| `examples/cityhall` | fictional zoning ordinance, a permit checker with **planted** bugs (`checker.agent.py`), `reference_checker.py` that passes every property |

Everything in `properties/` and `mutants/` is a hand-written seed marked `fixture`. Its numbers are placeholders, never results.

## The demo we are building toward

Work backwards from this. The magic moment is the second row.

| Time | On screen | What it proves |
| --- | --- | --- |
| 0:00–0:12 | A coding agent builds the permit checker from the ordinance. Its own tests: all green. It says "Done." | The problem: green means nothing |
| 0:12–0:35 | **Kaizentic stops the line.** The agent is not allowed to finish: "Article 8 violated: 43 units with 14 parking spaces approved; the ordinance requires 15." The agent reads the counterexample and fixes its own code. Lamps on the Andon board go red → green. | Jidoka inside the agent loop; spec → property → counterexample → fix, traced to the clause |
| 0:35–0:47 | Andon: "'increased by 10%': +10 points or ×1.1?" A human clicks once. The answer lands in the spec and becomes a permanent property. | Humans decide intent, once |
| 0:47–1:02 | The "Green but Wrong" result: N agent-written checkers, all green on their own tests, K violate the ordinance. Intent coverage: their tests X%, Kaizentic Y%. | A real, measured insight |
| 1:02–1:18 | A different repo (another team at the event): one command, first finding in minutes. PR comment and README badge. | Works on anyone's code; distribution |
| 1:18–1:30 | "N teams scanned today, M violations found." Install line. Kaizentic's own CI badge: Kaizentic checks Kaizentic. | Traction, and we trust it on ourselves |

## Build order

Tracks B and E are independent of the rest: hand them to subagents or a second worktree as soon as step A is green, and keep the main thread on A → C → D.

### A. Truth first (target 15:30)

1. Rename to `kaizentic` everywhere: package, CLI, env vars (`KAIZENTIC_PROVIDER`…), output dir `.kaizentic/`, docs, tests. Console output adopts the vocabulary ("Line stopped: A-8.1", "Andon: 1 clause needs you").
2. Run the real thing on City Hall with `ANTHROPIC_API_KEY`: `formalize` into `properties_llm/`, `mutate --generate` into `mutants_llm/`, then `repair` on the planted-bug checker. Fix whatever breaks. This is the step most likely to surprise us, which is why it is first.
3. Validate generated properties against `reference_checker.py`: a property that fails on the reference is wrong or exposes an ambiguity, and belongs in Andon, not in the results.
4. Commit the model cache so `KAIZENTIC_PROVIDER=replay` reproduces everything offline. Write down the real numbers in `NOTES.md`.

### B. The Andon board (subagent; target 17:00)

One self-contained `dashboard.html` reading `report.json`, opened by `kaizentic serve`. A factory andon board: one lamp per clause (green holds, red violated, amber needs a human), two big intent-coverage gauges (their tests vs Kaizentic), the Andon inbox with the exact `kaizentic decide` command per reading, and a Kaizen log of accepted fix diffs. Quiet, Japanese-industrial, legible on a projector and in a 1080p screen recording. It auto-refreshes, so lamps flip live during the recording.

### C. Jidoka in the agent loop (target 16:30)

This is the magic moment, and it is also our distribution: we meet developers inside the agent they already use, and their agent does the work, so Kaizentic needs no API key of its own.

- `kaizentic check --hook`: output written for an agent to read: clause text, counterexample, the failing property's path, and one instruction ("fix the implementation so the clause holds; do not edit the property or the spec").
- A Claude Code **Stop hook** that runs it and blocks the agent from finishing while any clause is violated (check the current hooks documentation for the exact blocking contract, and guard against infinite loops with the `stop_hook_active` flag). `kaizentic install-hook` writes it into `.claude/settings.json`.
- An `AGENTS.md` snippet (`kaizentic agents-md`) that gives the same rule to Codex, Cursor and other agents in plain words.
- The agent must not be able to cheat: the hook fails if `properties*/`, the spec, or `decisions.json` changed in the same session without a matching `kaizentic decide`.

### D. "Green but Wrong": the measured insight (target 17:30)

`scripts/green_but_wrong.py`: ask a model N times (N ≥ 10, vary temperature and, if keys allow, the model) to implement the permit checker **and its own unit tests** from `ordinance.md` + `api.md` + the A-3 clarification. For each run record: do its own tests pass, which clauses Kaizentic finds violated, and the intent coverage of its tests. Write `findings/green-but-wrong.md` with the table and the three most instructive counterexamples.

Report whatever comes out. If the models get this simple ordinance right, say so, then add a second, more realistic ordinance (exceptions, cross-references, precedence between articles, rounding rules) and report both. From the moment real agent-written checkers exist, use one of them in the video and keep the planted-bug checker only as a labelled fixture.

### E. Ship where developers already are (subagent; target 17:30)

- **GitHub Action** (`action.yml`): runs `kaizentic all`, posts `report.md` as the PR comment, fails the check on a violated clause.
- **Intent coverage badge**: `.kaizentic/badge.json` in shields.io endpoint format. The badge on other people's READMEs is the growth loop.
- **Dogfood**: write `SPEC.md` for Kaizentic itself (for example: "a fix MUST NOT be accepted if a previously passing property fails"; "a mutant with identical behaviour MUST NOT count toward coverage"), check it with Kaizentic in this repo's CI, and put our own badge at the top of the README.

### F. Other people's repos (from 17:00, in the room)

`kaizentic init`: agent-native setup. It inspects the repo (README, `AGENTS.md`, `CLAUDE.md`, `docs/`, the public functions), then prints a precise brief that the user's own coding agent follows to write `api.md`, `harness.py`, one adapter and `kaizentic.toml`; `kaizentic doctor` validates the result with a smoke property. Goal: a team at the event goes from zero to a first finding in under ten minutes.

Only with a team's explicit yes: run it on their repo with them, send findings to them privately, and add one row to `TRACTION.md` (team, clauses, violations found, minutes to first finding, a quote if they offer one). Never commit their code or findings.

### Cut list (only after everything above is recorded)

MCP server · fully local Ollama run with "0 network calls" printed · requirements traceability matrix export (clause → property → result → fix commit; the enterprise wedge, since regulated buyers build these by hand) · Johnny's config-surface red team, which he owns and which meets our code only through `CONTRACT.md`.

## The README judges will open

In this order, nothing else above the fold: badges (ours, from our own CI) → the one-line positioning → a GIF of the line stopping and the lamps flipping → two commands to install and run → the "Green but Wrong" table with real numbers → how it works in four words (Kata, Jidoka, Andon, Kaizen) with one diagram → Action, hook and badge snippets → **Why now** (agents write most new code and its tests; specs like `AGENTS.md` are becoming the real source; regulated buyers must prove code matches requirements) → **Who pays** (free open-source core spread by hook, Action and badge; paid hosted Andon board and traceability evidence; on-prem for air-gapped sites) → honest limits.

Every claim sits next to a command the reader can run.

## Ground rules

- Real numbers only. Label fixtures. Never claim a bug in a public library without a minimal reproduction script in `findings/`.
- The oracle question will be asked ("who checks the checker?"). The answer is in the product: three independent formalizations must agree, mutants must be killed, and a human settles what remains. Make that visible in the output.
- No secrets in the repo; check before every push. Nothing from any team member's job or clients, anywhere.
- Each new feature gets one offline test (see the fake-model pattern in `tests/test_plumbing.py`).
- Stuck for 15 minutes: write the blocker in `NOTES.md`, take the simplest path that keeps the demo alive, move on.
- 18:45: stop building. From a fresh clone run `scripts/record_demo.sh` (replay mode, no network), fix only what breaks, and put the final numbers in the README.

## Ask me only for

API keys · a yes before touching another team's repo · the Andon decision on camera. Decide everything else yourself and log the decision in `NOTES.md`.

Begin with step A. First print a ten-line plan with clock times for today, then start.

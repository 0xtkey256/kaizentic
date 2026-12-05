# Claude Code prompt — Kaizentic @ c0mpiled-15

> Paste everything below into Claude Code, opened at the root of the repo.
> Repo: https://github.com/0xtkey256/kaizentic

---

You are the founding engineer of **Kaizentic**, and today you are building it to win **c0mpiled-15: SanFransokyo #3** (a Transpose Platform hackathon with Y Combinator alumni, Tokyo, Sat Dec 5 2026). Hard deadline: **video + GitHub URL submitted by 20:15 JST** (official close 20:30). The repo is public at `https://github.com/0xtkey256/kaizentic`. Work in small, working commits; never leave `main` broken.

## 1. The bet (read this first, it decides every trade-off)

Coding agents now write the code **and** the tests, so green CI means nothing. Teams are shipping software from "software factories" (agents + `AGENTS.md` + skills + MCP servers) with no check that the output does what the spec says, and no check that the factory itself is safe.

**Kaizentic is CI for intent.** It turns a spec into executable properties, checks the code against them, asks a human only when the spec is genuinely ambiguous, fixes violations with a no-regression repair loop, and scores every test suite with a new metric: **intent coverage** (the share of spec mutants a suite catches).

- Positioning, one line: **"Codecov measured lines. Kaizentic measures intent."**
- Pitch line: **"Everyone built a software factory. We built the kaizen for all of them."**
- Vocabulary (use it consistently in CLI output, README, dashboard): **Kata** = the spec as clauses · **Jidoka** = stop the line on a violation · **Andon** = the human decision inbox · **Kaizen** = the repair loop that writes fixes and human answers back.

## 2. Who judges, and what wins

- **Sean Grove** (Linzumi, ex-OpenAI Model Spec): the spec is the durable record of intent; code is a lossy projection; human decisions and verification are the new bottleneck. Show spec → property → counterexample → fix, every step traced to a clause ID, and a decision inbox.
- **Jamison Mercurio** (GBrain, Garry Tan's agent memory): agents that work while you sleep; one-off fixes turned into permanent skills with tests. Show that every human answer and every fix becomes a permanent regression property and a spec clarification, so each run starts smarter.
- More judges are mostly YC-related. Build for **YC criteria**: make something people want (prove it with real usage **today**), a clear non-obvious insight, a big market with a sharp wedge, distribution built into the product, and founder-market fit.
- Theme fit: "Software Factory" covers SDLC stages 04 Testing & QA and 05 Code Review & Security, plus 07 Monitoring.
- YC RFS (Winter 2027): **AI for City Hall** (our showcase product), and **AI for the Air-Gapped Economy** (local-model mode, security accreditation evidence).

## 3. What already exists (do not rewrite it; extend it)

Python package `intentci/` (rename to `kaizentic/`, see P0):

| Module | Does |
| --- | --- |
| `split.py` | spec → clauses (rule-based for MUST/SHALL and Japanese 〜なければならない/〜てはならない; LLM for free prose) |
| `formalize.py` | clause → 3 independent Hypothesis property variants, validated by name/AST |
| `runner.py`, `pytest_plugin.py` | local runner; `results.json` contract in `CONTRACT.md` (Johnny's Docker runner plugs in here) |
| `ambiguity.py` | verdicts per clause: holds / violated / disputed / broken / untested; decision inbox; decisions written back to the spec |
| `mutate.py` | spec mutants → behavioural mutants → equivalence check → intent coverage per suite |
| `repair.py` | counterexample-guided repair; accept only if the clause holds and nothing regresses |
| `report.py`, `cli.py` | `report.md` (PR comment), `report.json` (dashboard); `intentci split/formalize/check/mutate/decide/repair/all` |
| `llm.py` | Anthropic / OpenAI / Ollama with record/replay cache (`INTENTCI_PROVIDER=replay` = offline, deterministic) |

Examples: `examples/semver/` (two real libraries; real finding: they disagree on patch-bumping `1.0.0-alpha`) and `examples/cityhall/` (fictional zoning ordinance, agent-style permit checker with planted subtle bugs, `demo.sh`).
**Important:** properties and mutants in the examples are hand-written seeds marked `fixture`. Never present their numbers as model output.

Run `pip install -e ".[anthropic,semver-example]" && python -m pytest -q tests` first; all tests must stay green.

## 4. Priorities (timebox each; if a box runs out, ship what works and move on)

### P0 — by 15:30: rename + real model run
1. Rename package, CLI and env vars to `kaizentic` (`KAIZENTIC_PROVIDER`, `.kaizentic/` output dir). Keep a thin `intentci` alias only if it is free. Update README, CONTRACT, pyproject (`name = "kaizentic"`), tests.
2. With `ANTHROPIC_API_KEY` set, run `kaizentic formalize` on `examples/cityhall` into a **new** folder `properties_llm/`, and `kaizentic mutate --generate` into `mutants_llm/`. Fix whatever breaks in prompts/validation. Commit the cache so `KAIZENTIC_PROVIDER=replay ./demo.sh` reproduces the run offline.
3. Run the full City Hall demo end to end including `kaizentic repair`. Acceptance: all clauses hold after repair, diffs saved, no regressions. Record the real numbers (violations found, rounds, intent coverage of unit tests vs Kaizentic).

### P1 — by 17:00: zero-config onboarding (this is the PMF lever)
Today a user must hand-write `api.md`, `harness.py` and adapters. Nobody at the event will do that. Build **`kaizentic init`**:
- Reads the repo (README, `AGENTS.md`, `CLAUDE.md`, `docs/`, `spec*.md`, public functions of the main module).
- Uses the model to draft `api.md`, a `harness.py` with strategies, one adapter that wraps the user's real entry points, and `kaizentic.toml`.
- Validates by importing the adapter and running one smoke property. Prints exactly what it inferred and what the user should check.
- Acceptance: `kaizentic init && kaizentic all` works on a fresh clone of a small public Python repo with a README spec, in under 5 minutes, with no hand edits. Pick one and put it in `examples/`.

### P1 — by 17:30: distribution built into the product
- **GitHub Action** (`action.yml`, composite): runs `kaizentic all`, posts `report.md` as a PR comment, fails the check on a violated clause (jidoka), and uploads `report.json`.
- **Intent coverage badge**: write `.kaizentic/badge.json` in shields.io endpoint format. A README badge is the viral loop (it worked for Codecov).
- **MCP server** (`kaizentic mcp`, stdio): tools `check`, `explain_clause`, `decide`, `repair` so Claude Code / Cursor / Codex can verify their own work against the spec before saying "done". Also document a Claude Code **Stop hook** that runs `kaizentic check` and blocks on violations.
- Use `npx`-free install for now: `pipx install kaizentic` / `uvx kaizentic`. Make the README's first line the install + run command.

### P2 — by 18:30: the Andon board (dashboard for the video)
One self-contained `dashboard.html` reading `report.json` (no build step): a factory **andon board**, one lamp per clause (green holds, red violated, amber ambiguous), big intent-coverage gauges (unit tests vs Kaizentic), the Andon inbox with Approve buttons that print the `kaizentic decide` command, and the Kaizen log of repair diffs. `kaizentic serve` opens it. Design: clean, Japanese-minimal, readable on a projector.

### P2 — event traction (do this in parallel from 16:00, it is our PMF proof)
- **Opt-in "intent scan" for other teams**: a `kaizentic scan <git-url>` that clones to a temp dir, runs `init` + `check`, and writes a private report. Only run it on repos whose owners said yes in Discord. Never publish their findings; never commit their code or results to our repo.
- Keep a `TRACTION.md` table: team (with permission) · repo · clauses · violations found · minutes to first finding · quote. The pitch slide is "N teams, M real violations, in one afternoon".

### P3 — only if everything above is done
- Air-gapped mode: `KAIZENTIC_PROVIDER=ollama` end to end with a local coder model; print "no network calls made". Ties to the Air-Gapped Economy RFS.
- `kaizentic rtm`: export a requirements traceability matrix (clause → property → result → fix commit) as CSV/Markdown. In government and defense procurement such matrices are mandatory and still built by hand in spreadsheets; this is the enterprise wedge.
- Johnny's layer: config-surface scan of `AGENTS.md` / skills / MCP tool descriptions for prompt injection and secrets, with canary tokens. Coordinate through `CONTRACT.md`; don't duplicate his runner.

## 5. The 90-second video (build toward this exact script)

| Time | Screen | Point |
| --- | --- | --- |
| 0:00–0:10 | Agent-built permit checker, 8/8 unit tests green | "Agents write the code and the tests. Green means nothing." |
| 0:10–0:30 | `kaizentic all`: red lamps on the andon board; counterexample "43 units, 14 spaces approved; the ordinance needs 15" | Spec → property → counterexample, traced to Article 8 |
| 0:30–0:40 | Andon: "increased by 10%: +10 points or ×1.1?" → human clicks | Humans decide intent, once |
| 0:40–0:55 | `kaizentic repair`: fixes land, regression check, all green; coverage gauge unit tests ~60% vs Kaizentic ~100% (use the real numbers) | Kaizen loop |
| 0:55–1:10 | `kaizentic init` on a stranger's repo / a team at the event; first finding in minutes | Zero config, works on anyone's code |
| 1:10–1:30 | PR comment + badge + MCP in Claude Code; "N teams scanned today"; install line | Distribution and traction |

Keep a `scripts/record_demo.sh` that runs this from a clean state with `KAIZENTIC_PROVIDER=replay` so the recording never depends on the network.

## 6. README (judges will open the GitHub link)

Order: badge row → one-line positioning → 20-second GIF or screenshot of the andon board → install + run (2 commands) → "Why now" (3 bullets) → how it works (Kata / Jidoka / Andon / Kaizen with one diagram) → results (real numbers, labelled) → GitHub Action / MCP / badge snippets → YC RFS fit → roadmap → honest limits. No marketing fluff; every claim backed by a command the reader can run.

**Why now** to state: coding agents produce most new code; tests are agent-written too; specs (`AGENTS.md`, RFCs, ordinances) are becoming the real source code; regulated buyers (city halls, defense, finance) must prove code matches requirements.

**Market and GTM** to state briefly: bottom-up open source for every team using coding agents (Action + badge + MCP = built-in distribution, like Codecov/Snyk); top-down wedge in regulated software where traceability is mandatory (government contractors, air-gapped sites). Business model: free OSS core, paid hosted dashboard + RTM/compliance evidence + on-prem for air-gapped.

## 7. Rules

- Honesty over hype: label fixtures, never claim a bug in a public library unless reproduced by a minimal script committed in `findings/`, report real numbers even when lower.
- No secrets in the repo (check before every push); `.env` stays ignored. No other teams' code or findings in the repo.
- Don't use work or client information of any team member anywhere (code, prompts, examples, video).
- Every new feature gets at least one offline test (use the fake-LLM pattern in `tests/test_plumbing.py`).
- Commit after each working step with a clear message; push at least every 45 minutes.
- If blocked for more than 15 minutes on one thing, write down the blocker in `NOTES.md`, take the simplest path that keeps the demo working, and move on.
- At 18:45 stop adding features: freeze, run `scripts/record_demo.sh` from a fresh clone, fix only what breaks, update README numbers.

## 8. Ask me (the human) only for

API keys, permission before scanning another team's repo, the final product name if you think it should change, and the A-3.1 Andon decision on camera. Decide everything else yourself and note it in `NOTES.md`.

Start now with P0. Before coding, print a 10-line plan with timestamps, then go.

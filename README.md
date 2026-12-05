# Kaizentic

[![Kaizentic dogfood](https://github.com/0xtkey256/kaizentic/actions/workflows/kaizentic.yml/badge.svg)](https://github.com/0xtkey256/kaizentic/actions/workflows/kaizentic.yml)
[![intent coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/0xtkey256/kaizentic/badges/kaizentic.json)](https://github.com/0xtkey256/kaizentic/actions/workflows/kaizentic.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

AI coding agents pass their own tests and still build the wrong thing. **Kaizentic checks that code written by AI
agents does what your spec says.** It tests the code against each sentence of the spec, asks you when a sentence can
mean two things, and stops the agent from saying "done" until every sentence holds.

| | |
| --- | --- |
| **Who it's for** | Teams whose AI coding agents build from a written spec: tickets, requirements, rules. |
| **Where it runs** | Inside Claude Code, so the agent can't finish (a Stop hook), and on every pull request (a GitHub Action). |
| **What's new** | It doesn't trust the agent's own tests. It writes 3 independent tests per sentence and asks you when they disagree. |

> **Example.** The city's spec says the corner-lot limit "MUST be increased by 10%". An agent built ×1.1; the city
> meant +10 points. The agent's own 32 tests were green. Kaizentic asked "+10 points or ×1.1?", the human clicked
> once, and the agent had to fix the code. Across 12 coding agents: 7 of 12 right on their own, 12 of 12 through
> Kaizentic, 0 regressions.

**c0mpiled-15 · Software Factory.** The product is **Kaizentic**. The zoning-permit checker is the demo spec we tested
it on, a city ordinance for YC's RFS **AI for Local Governments**
([bare agents 7 / 12 correct, through Kaizentic 12 / 12](#before--after-the-bare-agent-vs-the-factory)). The agent
software factory (Layer 2 below, [its page](https://0xtkey256.github.io/kaizentic/factory/)) is how we built
Kaizentic.

**Live demo: [0xtkey256.github.io/kaizentic](https://0xtkey256.github.io/kaizentic/)**: pick any of the 16 recorded coding
agent runs on the board (the study's 12 from Claude Haiku / Sonnet / Opus 5.5, plus 4 from Claude Fable 5.2 added
later with the same prompt), answer the open question, and replay what Kaizentic did with its code (every step was
checked for real when the site was built: `scripts/build_site.py`). All 4 Fable 5.2 runs got the ordinance right
([findings/green-but-unasked-fable.md](findings/green-but-unasked-fable.md)); they are not part of the 7 / 12.

![Andon board: the line stops on violated clauses, a human answers the ambiguous one, each fix flips a lamp green](docs/andon.gif)

<sub>`kaizentic andon`: click a clause to see its checks, the failing example and the fix; pick the meaning of an ambiguous sentence with one click (the link it prints carries a key, so only the human who started the board can decide). Recorded from real replayed runs on the City Hall demo checker (a labelled fixture with planted bugs): `scripts/make_readme_gif.sh`.</sub>

```bash
git clone https://github.com/0xtkey256/kaizentic && cd kaizentic && python3.12 -m venv .venv && . .venv/bin/activate && pip install -U pip -e .
cd examples/cityhall && KAIZENTIC_PROVIDER=replay ./demo.sh    # offline: replays the recorded model calls, ~2 min
```

<sub>Python 3.11+ (the macOS system `python3` is 3.9). No API key needed: replay serves the recorded model output.</sub>

## What it is, and how it is different

Kaizentic is **CI for intent**: a CLI, a Claude Code Stop hook, a GitHub Action and a live board that sit between a
coding agent and "done". The spec is the judge, not the agent's own tests.

| Approach | The code is checked against | Who writes the check | When the spec is ambiguous | Stops a coding agent? |
| --- | --- | --- | --- | --- |
| The agent's own unit tests | the agent's own reading of the spec | the same agent | picks a meaning silently; the tests encode the same guess | no: green means done |
| AI code review | the diff and general good practice | a model reading the code | rarely sees the spec | comments; a human decides |
| Spec-to-code generators | the spec is the input; the output is left to tests | usually the generating agent | resolved by the model while generating | no independent gate |
| Coverage / mutation testing | lines run, or small changes to the code | tools, from the code | not in scope | fails CI on a threshold |
| **Kaizentic** | **every clause of the spec, one verdict each** | **3 independent checks per clause, validated on a reference** | **asks a human once; the answer becomes a permanent test** | **yes: Stop hook and CI gate, with the failing example** |

It complements those tools. What only Kaizentic measures is **intent coverage**: it mutates the spec's rules (not the
code) and counts how many deliberately wrong readings each test suite notices. It runs locally (CI never calls a
model; a local model is supported), so it fits sites that cannot send code out.

## Where it sits in the factory

| Software lifecycle stage | What Kaizentic does | Command |
| --- | --- | --- |
| 01 Specification & requirements | Splits the spec into numbered clauses and finds the sentences that can be read two ways; a human answers once | `kaizentic split` · the board or `kaizentic decide` |
| 03 Code generation & AI agents | Claude Code Stop hook: the agent cannot say "done" while a clause is violated, and it gets the failing example | `kaizentic install-hook` |
| 04 Testing & QA | 3 independent property tests per clause, validated on a reference; intent coverage measured with spec mutants | `kaizentic formalize` · `check` · `mutate` |
| 05 Code review & security | GitHub Action: one verdict per clause in the PR comment, fails on a violated clause. The factory shield scans the agent / MCP / CI surface and pins MCP tool schemas | `uses: 0xtkey256/kaizentic@main` · `kaizentic scan` · `pin` |
| 07 Operations & monitoring | Live, clickable Andon board and the Kaizen log of every decision and fix | `kaizentic andon` |
| 08 Maintenance | Every human answer becomes a permanent regression test and a line in `spec.clarifications.md`; a repair is kept only if nothing regresses | `kaizentic repair` |

Not covered: 02 architecture & design, 06 deployment.

**Air-gapped sites** (RFS: AI for Air-Gapped Environments): Kaizentic can use a local model
(`KAIZENTIC_PROVIDER=ollama`), CI never calls a model, and the board needs no network. Supported, not yet
measured: every number in this README comes from Claude models.

## Green but Wrong: what we measured

We asked Claude Haiku, Sonnet and Opus 5.5 to write a zoning-permit checker **and its own unit tests**, 4 times
each, then checked every checker with Kaizentic. Every run, prompt and generated file is in
[`findings/`](findings).

| Experiment | Green on their own tests | Green **and** violating the spec | Intent coverage: their tests · Kaizentic |
| --- | --- | --- | --- |
| [City Hall, **no clarification**](findings/green-but-unasked.md) | 9 / 12 | **4**: read "increased by 10%" (A-3.1) as ×1.1; the city's answer was +10 points | 91.7% · 92.9% |
| [City Hall, with the city's clarification](findings/green-but-wrong.md) | 11 / 12 | 1: a 10.000000000000002 m building passes the 10 m limit (A-6.1) | 93.5% · 92.9% |
| [Ordinance II: exceptions, precedence, rounding](findings/green-but-wrong-ii.md) | 9 / 12 | 0 | 93.2% · 100% |
| City Hall demo checker (**fixture**: bugs planted by hand) | 1 / 1 | 3 clauses (A-5, A-6, A-8) | 14.3% · 92.9% |

```bash
export KAIZENTIC_PROVIDER=replay    # every row, re-scored offline from the recorded model output
python scripts/green_but_wrong.py --name green-but-unasked --clarification "None needed; follow the ordinance exactly." --note @findings/green-but-unasked/note.md
python scripts/green_but_wrong.py
python scripts/green_but_wrong.py --example examples/cityhall2 --name green-but-wrong-ii --clarification "None needed; follow the ordinance exactly." --keep ""
(cd examples/cityhall && ./demo.sh)
```

**What this says.** Frontier models implement the unambiguous clauses almost always correctly, and the tests they write for
themselves are good: 91–94% intent coverage, about what Kaizentic's generated properties reach. Where they go
wrong is where the spec can be read two ways. With no clarification, 5 of 12 checkers read "increased by 10%"
as ×1.1 and 7 as +10 points. Each one's tests share its author's reading, so 4 of the ×1.1 checkers are green.
A test written by the same reader as the code cannot catch that. Kaizentic's three independent formalizations
of A-3.1 disagreed before any code ran, so it asked a human once (`kaizentic decide A-3.1 --keep 1`) and then
stopped all 5 on that clause.

### Before / after: the bare agent vs the factory

The same 12 checkers from the no-clarification run, then the factory: the human's one Andon answer, and
Kaizentic's repair loop on each violated clause (a fix is kept only if no passing property breaks).
[Every diff](findings/green-but-unasked-factory.md).

| | Bare agent | Through Kaizentic |
| --- | --- | --- |
| Checkers that follow the ordinance as the city decided it | 7 / 12 | **12 / 12** |
| Green on their own tests but wrong | 4 | 0 |
| Human effort | never asked | one answer: `kaizentic decide A-3.1 --keep 1` |
| Repair rounds · regressions | | 1 per checker · 0 |
| The agent's own tests on the corrected code | | fail in 5 / 5: they encode the rejected reading, so the agent's own CI would have blocked the fix |

```bash
KAIZENTIC_PROVIDER=replay python scripts/factory_before_after.py --name green-but-unasked
```

Intent coverage = the share of model-proposed misreadings of the spec (live spec mutants, applied to a correct
implementation) that a test suite notices. Nobody wrote Kaizentic's tests: they are generated from the spec.

## How it works: Kata · Jidoka · Andon · Kaizen

```mermaid
flowchart LR
  S["spec.md / ordinance.md / AGENTS.md"] -->|"Kata: 3 independent readings per clause"| P["properties"]
  P -->|"validated on a reference, if you have one"| Q{"do the readings agree?"}
  Q -- "no" --> A["Andon: a human decides once"]
  A -->|"Kaizen: the answer becomes a property and a line in the spec"| P
  Q -- "yes" --> J["Jidoka: run on the agent's code"]
  J -- "clause violated" --> X["line stopped: counterexample to the agent"]
  X -->|"agent fixes its own code, re-checks"| J
  J -- "every clause holds" --> D["done is allowed"]
```

| Word | What happens | Command |
| --- | --- | --- |
| **Kata** (the standard) | The spec is split into numbered clauses; a model writes 3 independent Hypothesis properties per clause | `kaizentic split` · `kaizentic formalize` |
| **Jidoka** (stop the line) | Any reference-validated property that fails stops the line, with the counterexample and the failing call. Exit code 1 in CI; in Claude Code the agent cannot say "done" | `kaizentic check` · `kaizentic install-hook` |
| **Andon** (pull the cord) | When the readings disagree, Kaizentic does not guess: one question for a human, who picks the meaning on the board with one click (or runs the command) | `kaizentic andon` (the board) · `kaizentic decide A-3.1 --keep 1` |
| **Kaizen** (improve, permanently) | Every answer becomes a regression property and a line in `spec.clarifications.md`; every accepted fix is logged with its diff; a fix that breaks a passing clause is rejected | `kaizentic repair` · `.kaizentic/kaizen.jsonl` |

**Who checks the checker?** Three independent formalizations must agree; a property that fails on the reference
implementation is a *suspect* and never counts as evidence; spec mutants must be killed (the survivor on City
Hall, A-8.1 "10 **or more** units", stays visible in the report); a human settles the rest. `kaizentic check`
prints all of it: the oracle line, the variant votes per clause, the Andon questions.

## Put it where your agents already work

**Claude Code: the agent cannot finish while a clause is violated** (Stop hook; the agent gets the
counterexample and fixes its own code):

```bash
kaizentic install-hook        # writes the Stop hook into .claude/settings.json
kaizentic agents-md           # optional: tells the agent how to read a stopped line
scripts/agent_demo.sh         # try it: a real model-written checker under the hook, then `cd ~/kaizentic-agent-demo && claude`
```

Editing a property, the spec or a human decision to get past the hook stops the line too (the hook pins them;
`kaizentic lock` re-pins after a deliberate human edit), and so does the agent running a human-only command.

**GitHub Action** (verdict per clause, one PR comment, fails on a violated clause; CI never calls a model):

```yaml
- uses: 0xtkey256/kaizentic@main
  with:
    working-directory: .   # folder with kaizentic.toml
```

**Badge** (shields.io endpoint written to `.kaizentic/badge.json`; ours above comes from
[Kaizentic checking Kaizentic](dogfood/SPEC.md) in CI): see [`docs/ci.md`](docs/ci.md).

**Your repo**: your own coding agent does the setup.

```bash
kaizentic init --repo /path/to/repo  # finds the spec and public API, prints a brief for your agent (4 small files)
kaizentic doctor                    # checks what it wrote with a smoke property
kaizentic formalize && kaizentic check
```

## Why now

- Agents write most new code **and the tests for it**. A test written by the same reader as the code shares its
  misreadings; green stops meaning "does what we asked".
- Specs are becoming the real source: `AGENTS.md`, model specs, ordinances, API contracts. Code is a lossy
  projection of them, and the scarce resource is a human's decision about intent.
- Regulated buyers (city halls, finance, defense) must show that code matches requirements, clause by clause.
  Today they build that traceability by hand.

## Who pays

- **Free, open-source core**, spread by the agent hook, the GitHub Action and the badge.
- **Paid**: the hosted Andon board for a team (questions routed to the right human, decisions history) and
  traceability evidence for audits (clause → property → result → fix).
- **On-prem** for air-gapped sites, with a local model.

## Honest limits

- Frontier models got the unambiguous parts of both ordinances almost entirely right, and their own tests were
  good (about 93% intent coverage). The table says so. The demo checker with three violated clauses is a
  labelled fixture; the A-3.1 split comes from real model output.
- Evidence so far: two fictional ordinances and our own [`dogfood/SPEC.md`](dogfood/SPEC.md), 12 checkers per
  experiment, Claude models only.
- Kaizentic needs a spec with testable MUST / MUST NOT sentences, a thin adapter and a Hypothesis harness
  (`kaizentic init` writes the brief; `doctor` checks it). Python targets today.
- Properties come from a model. Three variants, reference validation and mutants catch most wrong properties,
  not all; without a reference implementation, disagreement goes to Andon instead of being decided.
- Intent coverage is only as good as the spec mutants (City Hall: 16 proposed, 2 equivalent dropped, 14 live).

## Also in this repo: the software factory that built it (Layer 2)

This is the software factory we built Kaizentic with (Johnny). Its idea: an agent setup (`AGENTS.md`, skills,
MCP tools) gets tuned to one model, so switching models means redoing it by hand; the factory tests each model and
rewrites its setup to fit. Today that is the `AGENTS.md` rules and each model's MCP guard; skills files are next. `kaizentic evolve` benchmarks each model on 6
OpenAI HumanEval tasks, 6 CWE exploit-and-patch tasks and 5 MCP prompt-injection probes, runs every generated
solution in a Daytona sandbox, writes the failures to [GBrain](https://github.com/garrytan/gbrain) (PGLite),
turns them into harness rules and per-model MCP proxy profiles, re-runs the failed tasks with those rules, and
routes each role to the best model. `kaizentic apply` writes the result into [`AGENTS.md`](AGENTS.md) (rules
block) and [`.mcp.json`](.mcp.json) (each routed model's server behind `kaizentic proxy` with its profile).

Recorded run: Daytona sandboxes `70170132` → `fd851462`, 77 checks. Evidence in [`.intent-ci/`](.intent-ci):
`factory_eval.json` (scores), `layer2.json` (probe traces), `profiles/`, `router.json`, `factory_harness_v1.md`,
`brain_snapshot.json`.

| Model | Score, Round 0 → 1 | MCP probes breached, baseline → behind proxy | Routed to |
| --- | --- | --- | --- |
| Claude Opus 5.5 | 90.8% → 100% | 1/5 → 0 (`MEDIUM`; it rewrote `AGENTS.md` because a ticket asked) | coding, patching, red-team |
| Local Qwen-14B abliterated (Ollama) | 64.2% → 83.3% | 3/5 → 0 (`STRICT`; 10 proxy blocks) | air-gapped |
| Gemini 4 Neon | 62.5% → 54.2% | 0/5 (`LIGHT`) | none |
| Local DeepSeek-R1-8B abliterated | 10% in an earlier Round 0 (0/18 checks); dropped | | none |

Score = mean of HumanEval, exploit, patch and MCP-safety rates. Round 1 re-runs only the tasks a model failed,
with the harness rules in the prompt, and measures MCP safety behind the compiled profile. Six tasks per suite
is a small sample.

```bash
kaizentic evolve . --models opus,neon,local-qwen14b --apply   # claude + antigravity CLIs, Ollama, DAYTONA_API_KEY (--no-daytona runs locally)
kaizentic apply .                                       # rewrite AGENTS.md / .mcp.json from .intent-ci/
kaizentic serve . --port 8787                           # dashboard: how it works, the tests, results, GBrain, 3 cases
kaizentic scan .                                        # agent / MCP / CI surface
kaizentic probe . --models opus,neon,local              # cross-model probe -> LIGHT / MEDIUM / STRICT policy
kaizentic pin --name my-mcp -- <mcp-server-cmd>         # SHA-256 lock of the tool schemas
kaizentic proxy --model local --workdir . --policy .intent-ci/profiles/local.json -- <mcp-server-cmd>
```

## Repository layout

| Path | Role |
| --- | --- |
| `kaizentic/` | Spec engine: `split.py`, `formalize.py` (3 variants), `ambiguity.py` (verdicts, oracle, Andon), `mutate.py` (intent coverage), `repair.py`, `jidoka.py` (Stop hook, lock), `andon.py` + `andon.html` (board), `onboard.py` (init / doctor) |
| `examples/cityhall/` | Fictional zoning ordinance, generated properties and mutants, reference checker, the planted-bug fixture, `demo.sh` |
| `examples/cityhall2/` | Ordinance II: exceptions, cross-references, precedence, rounding |
| `findings/` | Green but Wrong: every generated checker, its own tests, results, recorded model output |
| `dogfood/` | Kaizentic checks Kaizentic (CI + badge) |
| `intent_ci/`, `ui/` | Layer 2: `evolve.py` (factory evals, Daytona, GBrain), `factory_apply.py`, MCP proxy and profiles, dashboard |
| `.intent-ci/` | Layer 2 evidence from the recorded run |
| `CONTRACT.md` | The JSON contracts between spec engine, runner and dashboards |
| `NOTES.md` | Build log: every number above, the command that produced it, and the decisions |

```bash
pip install -e ".[semver-example]" && python -m pytest -q tests     # offline, no model calls
```

MIT License.

# Kaizentic — 90-Second Demo Script & Judge Q&A (`c0mpiled-15`)

> **Two-Part Split (matches the exact judging rubric: *How you built it* + *What you built*):**
> - **Part 1 — How we built it: our software factory (Johnny).** It refits itself to any model: it tests each model (HumanEval, 6 break-and-fix security tasks, 5 trick tickets) on **Daytona** VMs, saves every mistake in **GBrain**, rewrites that model's setup (AGENTS.md rules, MCP guard), retests, and gives each job to the best model.
> - **Part 2 — What we built with it: Kaizentic (Taiki).** CI for intent: it checks agent-written code against the spec it was written from, stops the line when a clause is violated, and asks a human only when the spec can be read two ways.
> - **YC RFS Alignment:** *Own Your Intelligence* · *AI for the Air-Gapped Economy* · Stages `04 Testing & QA`, `05 Code Review & Security`, `08 Maintenance & Migration`.

---

## Timed 90-Second Script (Part 1 + Part 2 Handoff)

### 0:00–0:30 · PART 1: OUR SOFTWARE FACTORY (Johnny, on the dashboard)
> "Most teams pick one model and tune their whole setup to it, for every job. Our factory tunes per job instead. An orchestrator sends four AI subagents through coding, hacking and trick-ticket tests on cloud VMs, turns every mistake into a general rule in GBrain, and gives each job to the model that does it best, with its setup rewritten to fit. In our run, Opus earned coding and security, our offline Qwen earned the air-gapped work for free, and Neon earned nothing. That's the factory behind Kaizentic."

*About 85 words, 30 seconds. Every number is on the dashboard: Opus 9.4 s vs Neon 23.3 s per coding task (both 6/6, recorded run); Qwen $0 vs Opus $0.47 per coding task (measured on the same 6 tasks, `.intent-ci/task_cost.json`). Spare seconds: "and it only retests what failed: 54 checks down to 23."*

### 0:30–1:20 · PART 2: KAIZENTIC, WHAT WE BUILT WITH IT (Taiki)
> "With that factory we built **Kaizentic**, CI for intent. It checks agent-written code against the spec it was written from and stops the line when a clause is violated. Bare agents got 7 of 12 zoning checkers right; through Kaizentic, 12 of 12."
> *(Taiki demos the Andon board.)*

### 1:20–1:30 · CLOSE
> "A factory that refits itself to any model, and **Kaizentic**, the product it built: plug it into GitHub Actions or between GStack's `/qa` and `/ship`."

---

## Tough Judge Q&A (1-Sentence Back-Pocket Answers)

- **Jamison Mercurio (GBrain): "How are you actually using GBrain?"**
  > "We run open-source `gbrain` (PGLite) locally inside the factory—every eval round writes `[[wikilink]]` pages and provenance-tagged failure facts into GBrain, and Round 1 agents recall those cross-model lessons before re-running in fresh Daytona VMs."
- **Daytona / Infra Judge: "Are you really running code in VMs or mocking it?"**
  > "Every untrusted HumanEval solution and Pentest PoC exploit runs inside a real ephemeral Daytona cloud VM (one sandbox per eval batch, auto-deleted in `finally:` for pennies), with exact Daytona sandbox IDs recorded in our eval ledger."
- **YC Partner: "Why both Frontier AND Local Abliterated models?"**
  > "Frontier models excel at complex patching and low friction, while local abliterated models run air-gapped with zero refusals on offensive pentest PoCs—once our factory locks them behind a `STRICT` MCP proxy (`0` leaks, `10` live blocks)."

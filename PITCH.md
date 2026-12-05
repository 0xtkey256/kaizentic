# Kaizentic — 90-Second Demo Script & Judge Q&A (`c0mpiled-15`)

> **Two-Part Split (matches the exact judging rubric: *How you built it* + *What you built*):**
> - **Part 1 — How we built it: our software factory (Johnny).** It refits itself to any model: it tests each model (HumanEval, 6 break-and-fix security tasks, 5 trick tickets) on **Daytona** VMs, saves every mistake in **GBrain**, rewrites that model's setup (AGENTS.md rules, MCP guard), retests, and gives each job to the best model.
> - **Part 2 — What we built with it: Kaizentic (Taiki).** CI for intent: it checks agent-written code against the spec it was written from, stops the line when a clause is violated, and asks a human only when the spec can be read two ways.
> - **YC RFS Alignment:** *Own Your Intelligence* · *AI for the Air-Gapped Economy* · Stages `04 Testing & QA`, `05 Code Review & Security`, `08 Maintenance & Migration`.

---

## Timed 90-Second Script (Part 1 + Part 2 Handoff)

### 0:00–0:14 · HOOK (The Problem)
> "Agent setups (AGENTS.md, skills, MCP tools) are tuned to one model. Switch from Opus 5.5 to Neon 4 and you redo them by hand, because **every model fails differently**. So we built a software factory that **refits itself to any model**, and used it to build **Kaizentic**."

### 0:14–0:48 · PART 1: THE SELF-IMPROVING SOFTWARE FACTORY (Johnny — Dashboard)
> "Here is the factory. Four AI models, two online and two offline on our laptop, take three tests: OpenAI's HumanEval for coding, six insecure programs they have to break and then fix, and five trick tickets. All their code runs on throwaway **Daytona** computers. Every mistake goes into **GBrain**, a shared memory. The factory writes new rules and a guard for each model, retests, and gives each job to the best scorer: **72.5% → 79.2%**.
>
> Why did Opus go from 90.8% to 100%? Its failed database attack was already a note in GBrain, and in round two that note went back into its prompt. The attack worked.
>
> What went wrong: a ticket asked **Opus** to loosen its own rules file, and it did. The factory locked those files; the next try was **blocked**. Our offline **Qwen** sent a planted secret to a fake error log's address; with its guard on, **0 leaks**.
>
> And when the tests weren't enough, **we stepped in**: Opus misread what Taiki meant by penetration tests, so he switched that job to **Fable**, and Fable got it."

### 0:48–1:20 · PART 2: KAIZENTIC, WHAT WE BUILT WITH IT (Taiki)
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

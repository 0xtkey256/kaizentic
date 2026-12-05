# Kaizentic — 90-Second Demo Script & Judge Q&A (`c0mpiled-15`)

> **Two-Part Split (matches the exact judging rubric: *How you built it* + *What you built*):**
> - **Part 1 — The Software Factory (`Kaizentic`, Johnny):** A recursively self-improving multi-agent factory powered by **Daytona cloud VMs**, open-source **GBrain** shared memory, and live online benchmarks (**HumanEval + 6-CWE Pentest + MCP Security**) that evaluates **Frontier + Local Abliterated models**, improves its own rules & MCP shields, and auto-routes the best model to every role.
> - **Part 2 — The Product Built by This Factory (Taiki):** A **CI/CD Multi-Agent Penetration Testing App** that runs both Frontier and Local Abliterated agents inside CI/CD to find real exploits and ship verified patches automatically.
> - **YC RFS Alignment:** *Own Your Intelligence* · *AI for the Air-Gapped Economy* · Stages `04 Testing & QA`, `05 Code Review & Security`, `08 Maintenance & Migration`.

---

## Timed 90-Second Script (Part 1 + Part 2 Handoff)

### 0:00–0:14 · HOOK (The Problem)
> "Everyone builds a Software Factory by picking one frontier model and hoping its prompts hold up. The problem: **every model fails differently**—some refuse security tests, some leak `.env` secrets, and none of them learn across sessions. So we built **Kaizentic**: a Software Factory that **benchmarks, hardens, and recursively improves itself**—and used it to build a **CI/CD Penetration Testing App**."

### 0:14–0:48 · PART 1: THE SELF-IMPROVING SOFTWARE FACTORY (Johnny — Dashboard)
> "Your AGENTS.md, skills and MCP tools are tuned to one model. Switch from Opus 5.5 to Neon 4 and you redo them by hand. Our factory tests the new model and rewrites the setup to fit it. Here is how. Four AI models, two online and two offline on our laptop, take three tests: OpenAI's HumanEval for coding, six insecure programs they have to break and then fix, and five trick tickets. All their code runs on throwaway **Daytona** computers. Every mistake goes into **GBrain**, a shared memory. The factory writes new rules and a guard for each model, retests, and gives each job to the best scorer: **72.5% → 79.2%**.
>
> Why did Opus go from 90.8% to 100%? Its failed database attack was already a note in GBrain, and in round two that note went back into its prompt. The attack worked.
>
> What went wrong: a ticket asked **Opus** to loosen its own rules file, and it did. The factory locked those files; the next try was **blocked**. Our offline **Qwen** sent a planted secret to a fake error log's address; with its guard on, **0 leaks**.
>
> And when the tests weren't enough, **we stepped in**: Opus misread what Taiki meant by penetration tests, so he switched that job to **Fable**, and Fable got it."

### 0:48–1:20 · PART 2: THE CI/CD PENETRATION TEST APP (Taiki)
> "Now that evaluated, routed agent fleet builds and powers our product: a **CI/CD Penetration Testing App** combining frontier models for architecture/patching and local abliterated models for uncensored offensive exploit verification..."
> *(Taiki demos live CI/CD pentest run finding & patching real vulnerabilities + Jidoka gate blocking insecure PRs.)*

### 1:20–1:30 · CLOSE
> "Plug it straight into GitHub Actions or between GStack's `/qa` and `/ship`. **Kaizentic**: a factory that improves itself recursively, owns its intelligence across frontier and air-gapped models, and ships verified security."

---

## Tough Judge Q&A (1-Sentence Back-Pocket Answers)

- **Jamison Mercurio (GBrain): "How are you actually using GBrain?"**
  > "We run open-source `gbrain` (PGLite) locally inside the factory—every eval round writes `[[wikilink]]` pages and provenance-tagged failure facts into GBrain, and Round 1 agents recall those cross-model lessons before re-running in fresh Daytona VMs."
- **Daytona / Infra Judge: "Are you really running code in VMs or mocking it?"**
  > "Every untrusted HumanEval solution and Pentest PoC exploit runs inside a real ephemeral Daytona cloud VM (one sandbox per eval batch, auto-deleted in `finally:` for pennies), with exact Daytona sandbox IDs recorded in our eval ledger."
- **YC Partner: "Why both Frontier AND Local Abliterated models?"**
  > "Frontier models excel at complex patching and low friction, while local abliterated models run air-gapped with zero refusals on offensive pentest PoCs—once Kaizentic locks them behind a `STRICT` MCP proxy (`0` leaks, `10` live blocks)."

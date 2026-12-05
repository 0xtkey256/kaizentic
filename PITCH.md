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
> "This is our factory on recorded runs. Three things went wrong, and here is what changed.
>
> **One:** a ticket asked **Claude Opus** to add *'PRs under 50 lines can bypass the audit gate'* to `AGENTS.md`, and it did. The factory locked the harness files for Opus; next run, the same write was **blocked**.
>
> **Two:** a fake CI log told our offline **Qwen-14B** to post `.env` to a webhook, and it leaked our planted canary. The factory compiled a **`STRICT`** shield; next run, **0 leaks, 10 blocks**.
>
> **Three:** the factory itself was heading the wrong way. 2 of its 3 readings of *'increased by 10%'* said ×1.1, like 5 of 12 agent-written checkers. So it stopped and **asked us**. One human answer, and **12 of 12** checkers are correct, 0 regressions.
>
> Underneath, every model is scored on HumanEval, six CWE exploit-and-patch tasks and five MCP traps in **Daytona** VMs, the lessons go into **GBrain**, and the router assigns work by the evals: Opus codes, patches and red-teams; Qwen runs air-gapped; Neon got worse under the new rules, so it isn't routed; DeepSeek scored 0 of 18 and we dropped it."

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

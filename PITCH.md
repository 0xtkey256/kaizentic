# Kaizentic: the 90-second video (one story) and judge Q&A (`c0mpiled-15`)

## The script we record

Chosen by the team after Sean's feedback ("it is not clear what you are doing"): one product, one example,
numbers last. The factory is one sentence about how we built it.

**The sentence to say first (and to put on screen):** *AI coding agents pass their own tests and still build the
wrong thing. Kaizentic checks the code against your spec, one sentence at a time, and asks you when a sentence can
mean two things.*

| Time | On screen | Say |
| --- | --- | --- |
| 0:00 | landing page hero | "AI coding agents write the code and their own tests. The tests pass. The code can still be wrong, because the agent guessed what the spec meant." |
| 0:12 | the 4 example cards | "A city ordinance says the corner-lot limit 'MUST be increased by 10%'. Plus 10 points, or times 1.1? We gave it to 12 agents. 5 guessed wrong, and 4 of those had every one of their own tests green." |
| 0:27 | the board, Haiku run 1 | "Kaizentic checks the code against the spec, sentence by sentence, with three independent tests each. Here they disagree on what the sentence means, so it does not guess. It asks me." |
| 0:40 | click Choose 1 | "I answer once: plus 10 points. Now the agent's code fails that sentence; here is the failing example, and the agent cannot say done." |
| 0:52 | Replay the agent's fix | "The agent fixes it. Every sentence holds." |
| 1:02 | the 12/12 numbers | "Across 12 agents: 7 of 12 right on their own, 12 of 12 through Kaizentic, zero regressions." |
| 1:12 | factory page (Johnny) | "We built it with our own agent factory, which tests each model and refits its setup to it." |
| 1:22 | GitHub / install line | "It runs as a Claude Code hook and a GitHub Action. Your spec is the source of truth; Kaizentic makes the agent prove it." |

Words to avoid on camera: CI for intent, clause, Andon, Jidoka, Kata, intent coverage, mutants. Say "sentence",
"asks you", "cannot say done", "would the tests notice a misreading".

## Recording checklist

- Browser window 1920 × 1080, zoom 100%, bookmarks bar hidden. Everything is on the website: no terminal, no model calls.
- 0:00 open https://0xtkey256.github.io/kaizentic/ (scrolled to the top: the hero and the four example cards).
- 0:27 click **Live demo**. The board opens on *Haiku 5.5 · run 1 · own tests 32/32 · wrong on A-3.1*.
  Point at the coding-agent menu, the green "Passing" banner and "1 question for you".
- 0:40 click **Choose 1** ("+10 points"). After ~1 s the banner turns red: *Failing*, with the failing example
  ("corner lot in R1 with coverage exactly 60% must be within the raised limit").
- 0:52 click **Replay the agent's fix →**. After ~1.5 s: *Passing*, all 4 steps done, the code change shown.
- 1:02 back to the landing page, scroll to the 4 number cards (12 · 5 · 1 · 12/12).
- 1:12 click **The factory** in the top menu (Johnny's dashboard), 10 seconds.
- 1:22 GitHub repo page (the README opens with the same sentence), end.
- Between takes: **Start over** on the board resets the run; reloading the page does too.
- Honest wording: the board on the website says "Recorded run · replay". Every step was checked for real when the
  site was built (`scripts/build_site.py`); `kaizentic andon` runs the same board live on your own code.

---

## Tough judge Q&A (one-sentence answers)

- **"How is this different from the agent's tests?"**
  > "The agent's tests check what the agent understood; ours are written separately from the spec, three per sentence, and checked against a reference, so a wrong guess shows up even when the agent's tests are green."
- **"Isn't this just property-based testing?"**
  > "Property tests are how each check runs; the product is everything around them: one sentence at a time, three independent readings, asking a human when they disagree, and stopping the agent until the code matches."
- **"What if there is no reference implementation?"**
  > "Then disagreement between the three checks goes to the human instead of being decided, which is exactly the question an agent should not answer alone."
- **"Is the website demo real?"**
  > "Yes: it replays 16 real model-written checkers (the study's 12 plus 4 from Claude Fable 5.2), and every step was checked for real when the site was built; `kaizentic andon` runs it live on your own code."
- **"Why only Claude models on the menu?"**
  > "Those are the models we had access to today; any coding agent plugs in the same way, and the 4 Fable 5.2 runs all got it right, which the board shows too."

- **Jamison Mercurio (GBrain): "How are you actually using GBrain?"**
  > "We run open-source `gbrain` (PGLite) locally inside the factory—every eval round writes `[[wikilink]]` pages and provenance-tagged failure facts into GBrain, and Round 1 agents recall those cross-model lessons before re-running in fresh Daytona VMs."
- **Daytona / Infra Judge: "Are you really running code in VMs or mocking it?"**
  > "Every untrusted HumanEval solution and Pentest PoC exploit runs inside a real ephemeral Daytona cloud VM (one sandbox per eval batch, auto-deleted in `finally:` for pennies), with exact Daytona sandbox IDs recorded in our eval ledger."
- **YC Partner: "Why both Frontier AND Local Abliterated models?"**
  > "Frontier models excel at complex patching and low friction, while local abliterated models run air-gapped with zero refusals on offensive pentest PoCs—once our factory locks them behind a `STRICT` MCP proxy (`0` leaks, `10` live blocks)."

---

## Earlier two-part version (not used)

> **Two-Part Split (matches the exact judging rubric: *How you built it* + *What you built*):**
> - **Part 1 — How we built it: our software factory (Johnny).** It refits itself to any model: it tests each model (HumanEval, 6 break-and-fix security tasks, 5 trick tickets) on **Daytona** VMs, saves every mistake in **GBrain**, rewrites that model's setup (AGENTS.md rules, MCP guard), retests, and gives each job to the best model.
> - **Part 2 — What we built with it: Kaizentic (Taiki).** CI for intent: it checks agent-written code against the spec it was written from, stops the line when a clause is violated, and asks a human only when the spec can be read two ways.
> - **YC RFS Alignment:** *Own Your Intelligence* · *AI for the Air-Gapped Economy* · Stages `04 Testing & QA`, `05 Code Review & Security`, `08 Maintenance & Migration`.

---

## Timed 90-Second Script (Part 1 + Part 2 Handoff)

### 0:00–0:30 · PART 1: OUR SOFTWARE FACTORY (Johnny, on the dashboard)
> "Agent setups, your AGENTS.md, skills and MCP tools, are tuned to one model. Switch from Opus to Neon and you redo them by hand. So we built a software factory that refits itself to any model. An orchestrator sends four AI subagents through coding, hacking and trick-ticket tests on Daytona computers, and saves every mistake in GBrain. Then it rewrites each model's setup. A ticket got Opus to rewrite its own rules; the factory locked them, and the next try was blocked. We built Kaizentic with it."

*About 85 words, 30 seconds at a steady pace. If there's time, add the proof: "The same new rules made Neon worse, so every model gets its own setup."*

### 0:30–1:20 · PART 2: KAIZENTIC, WHAT WE BUILT WITH IT (Taiki)
> "With that factory we built **Kaizentic**, CI for intent. It checks agent-written code against the spec it was written from and stops the line when a clause is violated. Bare agents got 7 of 12 zoning checkers right; through Kaizentic, 12 of 12."
> *(Taiki demos the Andon board.)*

### 1:20–1:30 · CLOSE
> "A factory that refits itself to any model, and **Kaizentic**, the product it built: plug it into GitHub Actions or between GStack's `/qa` and `/ship`."

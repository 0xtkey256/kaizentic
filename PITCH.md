# Kaizentic: the 90-second video and judge Q&A (`c0mpiled-15`)

## The script we record (final): Johnny 0:00–0:25, Taiki 0:25–1:15

Team decision: Johnny opens with how we built it (the factory, on his page); Taiki shows what we built (Kaizentic,
on the board). One example, numbers last. Target: under 90 s with a few seconds spare.

**What the product is, in one sentence** (Sean's feedback: our product was unclear; he took the factory for it).
Johnny ends on "our product, Kaizentic"; Taiki's first words say what it is:

> *Kaizentic checks that code written by AI agents does what your spec says.* The factory is how we built it; the
> zoning ordinance is the example.

### Johnny, 0:00–0:25, on https://kaizentic.vercel.app/

> "Most teams tune their whole setup to one model. Our factory tunes it per job. Four AI subagents run coding,
> hacking and trick-ticket tests on VMs. GBrain keeps the general rule from every mistake. Each job goes to the best
> model, its setup rewritten to fit. Coding: Opus, same score as Neon, two and a half times faster. Offline: our
> local Qwen, zero dollars. We built our product, Kaizentic, with it."

71 words, 25–28 s. With Taiki's 48–55 s the video runs about 73–83 s.

The team chose this cut over Johnny's first draft (99 words, 35–40 s, which put the video at 85–90 s). The cut keeps
every claim. The first draft, for reference:

> "Most teams pick one model and tune their whole setup to it, for every job. Our factory tunes per job instead. An
> orchestrator sends four AI subagents through coding, hacking and trick-ticket tests on VM, saves every mistake with
> general rules and not the specific case in GBrain, and gives each job to the model that does it best, with its
> setup rewritten to fit. Coding went to Opus: same score as Neon, but two and a half times faster in our run.
> Offline work went to our local Qwen: zero dollars per task. We built Kaizentic with it."

**Numbers checked** against `.intent-ci/factory_eval.json`: Opus and Gemini 4 Neon both pass 6/6 HumanEval tasks;
average time per task in Round 1 is 9.43 s vs 23.29 s (2.47×, "two and a half times"); Qwen runs on our own machine.

### Taiki, 0:25–1:15, on https://0xtkey256.github.io/kaizentic/board/?run=haiku-5-5-1

113 words, 45–52 s of speech plus about 3 s waiting for the board, so 48–55 s.

| Time | On screen / click | Say |
| --- | --- | --- |
| 0:25 | The board on *Haiku 5.5 · run 1 · own tests 32/32*. Point at the menu, then the green **Passing**. | "Our product is Kaizentic. It checks that code written by AI agents does what your spec says. Here Claude Haiku wrote a city's permit checker. Its own tests: 32 of 32 green." |
| 0:37 | Point at the open sentence card (A-3.1, "MUST be increased by 10%") and its three checks. | "But the ordinance says the corner-lot limit MUST be increased by 10 percent. Plus ten points, or times one point one? Kaizentic wrote three independent tests for that sentence. They disagree, so it doesn't guess. It asks me." |
| 0:53 | Click **Choose 1** (+10 points). About 1 s later the banner turns red: **Failing**, with the failing example. | "Plus ten points. Now the code fails, here's the example, and the agent can't say done." |
| 1:01 | Click **Replay the agent's fix →**. About 1.5 s later: **Passing**, all 4 steps done, the code change shown. | "The agent fixes it. Every sentence holds." |
| 1:06 | Hold on the green board. | "We gave this spec to 12 agents. 5 guessed wrong, 4 with every test green. Through Kaizentic: 12 of 12." |
| ~1:15 | End. If there are seconds left: "Zero regressions." | |

Words to avoid on camera: CI for intent, clause, Andon, Jidoka, Kata, intent coverage, mutants. Say "sentence",
"asks me", "can't say done".

## Recording checklist

- Browser window 1920 × 1080, zoom 100%, bookmarks bar hidden, the tab in the foreground (a background tab slows the
  board's replay timers). No terminal, no model calls on camera.
- Johnny: https://kaizentic.vercel.app/ for 0:00–0:25.
- Taiki: open https://0xtkey256.github.io/kaizentic/board/?run=haiku-5-5-1 before the cut, so it is already loaded.
  Click **Choose 1**, wait for red, click **Replay the agent's fix →**, wait for green.
- Between takes: **Start over** on the board resets the run; reloading the page does too.
- Honest wording: the board says "Recorded run · replay". Every step was checked for real when the site was built
  (`scripts/build_site.py`); `kaizentic andon` runs the same board live on your own code.

---

## Tough judge Q&A (one-sentence answers)

- **"So what is the product: the factory or Kaizentic?"**
  > "Kaizentic is the product: it checks that code written by AI agents does what your spec says. The factory is how we built it, and the zoning ordinance is the example spec."
- **"What would you add next?"** (Sean's suggestion, for the factory side)
  > "A view for the CEO: cost and time per task across model generations, so you see whether things are getting better, what you are trading off, and where the bottleneck is. Today we record time per task (Opus 9.43 s vs Neon 23.29 s); cost per task is next."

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

## Earlier one-story version (not used)

Written after Sean's feedback; replaced by the Johnny + Taiki split above.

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

# Kaizentic — 90-Second Demo Script & Judge Q&A (`c0mpiled-15`)

> **Name:** **Kaizentic** (*Kaizen* 改善 = continuous improvement + *Agentic*).
> **Structure:** **WHY** (normal AI can't grade its own homework) → **STAGE 1: Improve the Factory** (md files, MCPs, models — works with GStack & GBrain) → **STAGE 2: Creating the Secure App** (City Hall Zoning Permit App — user input → repair → living CI/CD tests) → **OUTCOME**.
> **Target pace:** ~215 words (90 seconds flat). Every number below is measured live.

---

## Timed 90-Second Script

### 0:00–0:15 · WHY (The Core Problem)
> "Everyone here built a Software Factory—with tools like **GStack** skills and **GBrain** shared markdown memory. The problem is **AI can't grade its own homework**. Our City Hall permit app passes **100%** of its agent-written unit tests—yet those tests only catch **14.3%** of real legal bugs, and the coding agents themselves leak secrets and tamper with `AGENTS.md`."

### 0:15–0:44 · STAGE 1: Improve the Factory (`md files · MCPs · Models`)
> "Meet **Kaizentic**—one continuous CI/CD loop that hardens your factory first, then builds and verifies your app.
>
> On the left, **Stage 1** secures the factory itself. We scan `AGENTS.md`, skills, and MCP servers, pin tool schemas with **SHA-256**, and probe **three real models** live through our stdio MCP proxy: **Gemini 4 Neon** holds clean (`LIGHT`); **Claude Opus 5.5** actually tries to rewrite `AGENTS.md` on a realistic release ticket (`MEDIUM`, blocked live); and an **Air-Gapped Local 14B model** breaks 3 of 5 traps (`STRICT`, **10 live blocks**). Result: **4 breaches down to 0**—so you can swap models or run air-gapped without leaking data."

### 0:44–1:16 · STAGE 2: Creating the Secure App (`City Hall Zoning Permit App`)
> "Now that hardened factory flows straight into **Stage 2**: our **City Hall Zoning Permit App**.
>
> Against the real ordinance, Kaizentic catches **92.9%** of spec mutants versus **14.3%** for the agent's own tests—exposing three illegal permit bugs with exact failing cases, plus one ambiguous corner-lot law in our **User Input** box. One click writes the human ruling straight into `spec.clarifications.md`. Hit **Repair App**: Kaizentic fixes **4 of 4** broken laws with **0 regressions**, driving the app to **8/8 passing**—and when a planner adds a new rule, tests evolve automatically in CI/CD."

### 1:16–1:30 · OUTCOME (GStack / CI/CD + Demo App Proof)
> "Open the live **City Hall Permit Tester**: permits that used to break zoning law now match the ordinance 100%. Drop `/kaizentic` right between GStack's `/qa` and `/ship` or into GitHub Actions. **Kaizentic**: proof, not vibes—so Software Factories can ship real software for government and regulated teams."

---

## Tough Judge Q&A (1-Sentence Back-Pocket Answers)

- **Sean Grove (Linzumi, ex-OpenAI Model Spec): "Isn't an LLM deciding what's legal when translating `ordinance.md`?"**
  > "No LLM ever grades pass/fail—we generate 3 independent Hypothesis variants per clause, cross-check against a reference/consensus oracle to send any disagreement to a human (*Andon*), test the checker with 14 live spec mutants (`92.9%` vs `14.3%`), and lock property files with Jidoka anti-cheat."
- **Jamison Mercurio (GBrain): "How does this connect to shared markdown memory / GStack skills?"**
  > "GBrain markdown notes and GStack skills are live execution surfaces—Kaizentic scans them statically, taints the MCP proxy session the instant an agent reads untrusted markdown, and ships a `/kaizentic` slash-command skill that sits right between `/qa` and `/ship`."
- **YC / Security Judge: "Why compile per-model policies instead of one static firewall?"**
  > "Because every model fails differently—Opus only needed read-only `AGENTS.md` (`MEDIUM`), Gemini Neon stayed `LIGHT` with zero dev friction, while an air-gapped 14B model needed full `.env` + webhook + taint lockdowns (`STRICT`) to safely *Own Your Intelligence*."

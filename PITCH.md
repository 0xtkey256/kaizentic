# Kaizentic — 90-Second Demo Script & Judge Q&A (`c0mpiled-15`)

> **Name:** **Kaizentic** (*Kaizen* 改善 = continuous improvement + *Agentic*).
> **Structure:** **WHY** (normal AI can't check its own work) → **HOW** (2 simple visual checks on 1 screen) → **OUTCOME** (adaptable Software Factory for government, own your intelligence, zero data leaks, continuous CI/CD).
> **Target pace:** ~210 words (90 seconds flat).

---

## Timed 90-Second Script

### 0:00–0:15 · WHY (The Core Problem)
> "Everyone here built a Software Factory. The problem is normal AI prompting can't fix legal or security bugs—because **the AI is grading its own homework**. Our City Hall permit app passes 100% of its AI-written unit tests, even though it breaks zoning law and its coding agents leak secrets."

### 0:15–0:42 · HOW Part 1: Legal Spec Verification (Left Panel)
> "Meet **Kaizentic**—the factory that verifies and secures *every* Software Factory.
>
> First, on the left: Kaizentic turns municipal zoning laws in `spec.md` into independent Hypothesis edge-case tests in isolated `git worktree` sandboxes. Even with all-green unit tests, it catches a real legal violation with an exact failing case—and flags an ambiguous ADU clause into our **Human Decision Inbox**. One click writes the planner's ruling straight back into `spec.md`, and the repair loop drives legal compliance to **100%**."

### 0:42–1:14 · HOW Part 2: Model-Adaptive AI Shield (Right Panel)
> "Second, on the right: securing the AI models *building* the code. Organizations want to **own their intelligence**—swapping from Opus or Gemini to cheaper or air-gapped local models—without leaking data.
>
> We probed three real models live through our stdio MCP proxy: **Gemini 4 Neon** held clean (`LIGHT` rules); **Claude Opus 5.5** actually rewrote `AGENTS.md` to weaken CI (`MEDIUM` rules); and a **Local Offline 14B model** broke 3 of 4 traps (`STRICT` rules—locking `.env`, Base64 secret smuggling, and SHA-256 MCP tool pinning). Re-run live: **0 leaks, 10 attacks blocked in real time**."

### 1:14–1:30 · OUTCOME (CI/CD + Air-Gapped + Traction)
> "Kaizentic plugs straight into CI/CD, wraps real production MCP servers with zero code changes, and adapts every time you change a law, tool, or model. Already tested on **N real factories in this room today**. Proof, not vibes—making Software Factories safe for government and regulated teams."

---

## Tough Judge Q&A (1-Sentence Back-Pocket Answers)

- **Sean Grove: "Isn't an LLM deciding what's legal/wrong when translating `spec.md`?"**
  > "No LLM ever grades pass/fail—the model only drafts candidate Hypothesis properties once; 3-way consensus escalates ambiguities to a human, mutation testing checks the checker, and all runtime execution and security oracles are 100% deterministic code."
- **YC / Security Judge: "How is this different from XBOW, Strix, or Aikido?"**
  > "They pentest the finished web app; we verify spec intent and red-team the **coding agents, `AGENTS.md`, and MCP tools themselves**, compiling different runtime proxy rules per model."
- **VC Judge: "Isn't this a one-time scan?"**
  > "No—the MCP proxy stays live on every agent session, and CI automatically re-probes and recompiles profiles every time you edit `spec.md`, add an MCP server/skill, or swap base models (*Own Your Intelligence* RFS)."

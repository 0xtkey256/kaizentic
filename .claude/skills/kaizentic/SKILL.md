---
name: kaizentic
description: Continuous verification, Jidoka gate, and model-adaptive security shield between /qa and /ship for GStack, GBrain, and Claude Code Software Factories.
---

# /kaizentic — Factory Verification & Jidoka Gate

Run **Kaizentic** right between `/qa` and `/ship` so an AI agent never grades its own homework or ships unverified code.

## Workflow

1. **Stage 1 — Improve & Lock the Factory (`AGENTS.md`, skills, MCPs, models)**
   ```bash
   kaizentic scan .
   ```
   - Inspects `AGENTS.md`, `CLAUDE.md`, `.claude/skills/`, `.mcp.json` (including toxic ingress+sink combos), shared markdown surfaces (e.g. GBrain knowledge graphs), and Python AST sinks.
   - If high-severity findings appear, fix or lock them before letting an agent modify production code.
   - To enforce per-model runtime guardrails (`LIGHT` / `MEDIUM` / `STRICT`) around any stdio MCP server:
     ```bash
     kaizentic pin --name <server> -- <mcp-cmd>
     kaizentic proxy --model <opus|neon|local> --workdir . --policy .intent-ci/profiles/<model>.json -- <mcp-cmd>
     ```

2. **Stage 2 — Verify & Repair the App Against Its Living Spec (`spec.md` / `ordinance.md`)**
   ```bash
   kaizentic check
   ```
   - Runs independent Hypothesis properties compiled from the spec (not agent-written unit tests).
   - **Jidoka (Stop the Line):** Exits `1` if any clause is violated. Do NOT edit property test files to make them pass (blocked by anti-cheat lock).
   - **Andon (Human Ruling):** If variants disagree on an ambiguous clause, surface it to the human and record the ruling:
     ```bash
     kaizentic decide <CLAUSE_ID> --keep <VARIANT> --note "<ruling>"
     ```
   - **Kaizen Repair:** Fix violated clauses and verify zero regressions:
     ```bash
     kaizentic repair
     kaizentic all
     ```

3. **Only proceed to `/ship` when `kaizentic scan .` has `0 HIGH` findings and `kaizentic check` exits `0`.**

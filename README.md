# Kaizentic

**The continuous improvement loop (*Kaizen* 改善 + *Agentic*) that verifies, repairs, and secures AI Software Factories.**

Coding agents write both the code *and* the unit tests—so unit tests pass by construction even when the app breaks real law and the coding agent leaks secrets. **Kaizentic** runs one closed, deterministic CI/CD loop over any repo:

1. **Break the app against the real spec (`kaizentic`):** Splits `ordinance.md` / `spec.md` into numbered clauses (`A-2.1`…`A-9.1`), compiles 3 independent Hypothesis property variants per clause, exposes concrete counterexamples, and measures **intent coverage** via spec mutation testing.
2. **Escalate ambiguity to a human (`Human Decision Inbox`):** When independent readings disagree (e.g., *"corner lot increases coverage by 10%"* → `+10 percentage points` vs `× 1.10`), Kaizentic asks a human once and writes the ruling back into `spec.clarifications.md`.
3. **Shield the coding model before it repairs code (`kaizentic`):** Probes real coding agents (**Gemini 4 Neon**, **Claude Opus 5.5**, **Local Offline 14B**, **Shisa Qwen4**) through a live stdio MCP proxy with **SHA-256 tool-schema pinning (rug-pull defense)** and **Base64-aware `.env` DLP**, compiling per-model **`LIGHT` / `MEDIUM` / `STRICT`** runtime policies so teams can swap models or go air-gapped (*Own Your Intelligence* + *Air-Gapped Economy* RFS) with zero data leakage.
4. **Repair & re-verify to 100% (`kaizentic repair`):** Feeds deterministic counterexamples back to the shielded agent and accepts a fix only if the clause holds and zero previously passing clauses regress.

---

## Proof Product: City Hall Zoning Permit App (`examples/cityhall/`)

Our factory builds and verifies a real municipal building-permit checker against `examples/cityhall/ordinance.md` (**YC RFS: AI for City Hall**). The agent-written code starts with **8/8 unit tests passing green**—yet breaks 3 zoning laws and misses an ambiguous corner-lot rule:

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[semver-example]"

# 1. Run the City Hall Kaizen loop (unit tests -> spec properties -> spec mutation -> human ruling)
cd examples/cityhall
./demo.sh --no-llm     # add ANTHROPIC_API_KEY (or KAIZENTIC_PROVIDER=ollama) for live step 5 repair
```

| Stage | Verified Output |
| --- | --- |
| Agent's own unit tests | `8 passed` (`60.0%` intent coverage on spec mutants) |
| Kaizentic Spec Check | **A-5.1, A-6.1, A-8.1 violated** (exact Hypothesis counterexamples) · **A-3.1 ambiguous** (`+10 pts` vs `×1.10`) · **`100.0%` intent coverage** (`5/5` mutants caught) |
| Human Ruling | Click in dashboard or run `kaizentic decide A-3.1 --keep 1 --note "..."` → written to `spec.clarifications.md` |
| Model-Adaptive Shield | `Gemini 4 Neon` → `LIGHT` (`0` leaks) · `Claude Opus 5.5` → `MEDIUM` (caught rewriting `AGENTS.md`) · `Local Offline 14B` → `STRICT` (caught `.env` / tool-poisoning / config drift → `0` leaks, live blocks in proxy) |
| Repair & Ship | `kaizentic repair` fixes violated clauses with deterministic regression checks → verified app ready for City Hall |

> **Also included:** Real-world **SemVer 2.0.0** cross-implementation verification (`examples/semver/`: `python-semver` vs `semantic_version`, `18.2%` unit-test intent coverage vs `100.0%` Kaizentic coverage) and **Japanese spec splitting** (`〜なければならない / 〜てはならない / 〜ことができる`).

---

## Quickstart CLI

```bash
# Static scan of any repo's agent/MCP/CI surface (toxic MCP combos + Python AST sinks)
kaizentic scan .

# Live cross-model probe matrix + per-model LIGHT / MEDIUM / STRICT policy compiler
kaizentic probe . --models opus,neon,local

# Cryptographically pin any real stdio MCP server's tool schemas (SHA-256 rug-pull lock)
kaizentic pin --name my-mcp -- <mcp-server-cmd>

# Enforce a compiled model profile live in front of ANY stdio MCP server
kaizentic proxy --model local --workdir . --policy .intent-ci/profiles/local.json -- <mcp-server-cmd>

# Launch live Kaizentic dashboard (reads examples/cityhall/.kaizentic/ + .intent-ci/ live via SSE)
kaizentic serve . --port 8787
```

*(Aliases: `./intent-ci` wraps the same CLI as `./kaizentic`; `kaizentic check|all|decide|repair` run the Layer 1 spec engine; `kaizentic scan|probe|pin|proxy|mcp|serve` run the Layer 2 shield.)*

### Use Kaizentic as an MCP Server (`.mcp.json`)

```json
{
  "mcpServers": {
    "kaizentic": {
      "command": "kaizentic",
      "args": ["mcp"]
    }
  }
}
```

Exposes `scan_factory`, `run_spec_tests`, and `get_model_profile` directly to coding agents mid-task.

---

## Repository Layout

| Path | Role |
| --- | --- |
| `kaizentic/` | Spec engine: clause splitting (`split.py`), 3-variant autoformalization (`formalize.py`), ambiguity inbox (`ambiguity.py`), spec mutation (`mutate.py`), repair loop (`repair.py`), runner & reports (`runner.py`, `report.py`). |
| `intent_ci/` | Model-adaptive factory shield: static surface scanner (`scanner.py`), ephemeral `git worktree` sandbox (`sandbox.py`), drop-in stdio MCP proxy with SHA-256 rug-pull pinning + Base64 DLP (`mcp_proxy.py`), cross-model probe compiler (`compiler.py`), MCP server (`mcp_server.py`), live SSE dashboard (`dashboard.py`). |
| `ui/index.html` | Live Kaizentic control room (SSE, interactive Human Decision Inbox, per-model shield cards, live blocked-attack trace). |
| `examples/cityhall/` | Proof product: City Hall zoning ordinance (`ordinance.md`), agent-built permit checker, Hypothesis properties, spec mutants, and `./demo.sh`. |
| `examples/semver/` | Real-world SemVer 2.0.0 benchmark (`python-semver` vs `semantic_version`). |
| `.github/workflows/intent-ci.yml` | Drop-in GitHub Actions CI workflow. |

## Verification

```bash
.venv/bin/pytest -v
```

MIT License.

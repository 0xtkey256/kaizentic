# NOTES — build log for c0mpiled-15 (2026-12-05)

Real numbers only. Everything below was produced by the commands next to it; the model cache is
committed, so `KAIZENTIC_PROVIDER=replay` reproduces it offline.

## Step A: the real thing on City Hall (`examples/cityhall`)

Model: `claude-sonnet-5-5` through the developer's own Claude Code login (`KAIZENTIC_PROVIDER=claude-code`,
no API key). Cache: `examples/cityhall/.kaizentic/cache/`.

| What | Command | Result |
| --- | --- | --- |
| Formalize | `kaizentic formalize --variants 3` | 24/24 property files valid on the first try, 50 s (8 clauses × 3 variants, parallel) |
| Oracle | `kaizentic check` with `reference = "reference_checker.py"` | 22/24 properties agree with the reference; 2 contradict it: A-3.1 v2 and v3 read "increased by 10%" as ×1.1, v1 as +10 points → Andon |
| Jidoka on the planted-bug checker | `kaizentic check` | A-5.1 violated (2/3 variants), A-6.1 (3/3), A-8.1 (3/3); A-3.1 in Andon |
| Unplanned finding | (same) | A-5: the agent's checker reports A-5 whenever A-4 fires on a narrow road (`min(FAR, road×0.4)`), and uses 40% for zone C instead of 60% |
| Spec mutants | `kaizentic mutate --generate` | 16 model-proposed misreadings → 2 equivalent (dropped) → 14 live, applied to the reference |
| Intent coverage | (same) | **Kaizentic properties 92.9% (13/14) · agent's own unit tests 14.3% (2/14)** |
| Survivor | (same) | A-8.1/m2 "10 **or more** units": no generated property probes exactly 10 units. Real gap, kept visible |
| Human decision | `kaizentic decide A-3.1 --keep 1 --note "..."` | v1 becomes the regression property; note written to `spec.clarifications.md` |
| Repair | `kaizentic repair` | 4/4 clauses fixed (A-3.1, A-5.1, A-6.1, A-8.1), 1 round each, 0 regressions; re-check: 8/8 hold, exit 0 |
| Offline replay | `KAIZENTIC_PROVIDER=replay ./demo.sh` | full demo, 1 min 50 s, no network |

The hand-written seeds (`properties/`, `mutants/`, config `kaizentic.fixture.toml`) are fixtures; their
numbers (60% vs 100%) are placeholders and are not quoted anywhere as results.

## Decisions (made without asking, per the brief)

- **Workspace**: repo cloned to `~/Development/kaizentic`; commits use the repo-local identity
  `Kaizentic <kaizentic@example.com>`, like the earlier `Intent CI` commits.
- **`claude-code` provider**: `claude -p` with no tools, empty cwd, no settings sources. It needs no API key
  and fits the distribution story ("their agent does the work"). It has no temperature setting, so
  variants differ by prompt angle and cache tag.
- **Oracle rule**: a property that fails on the reference implementation is a *suspect*: it never counts as
  evidence and sends its clause to Andon until a human decides. A reference-validated property that
  fails on a target is a violation, even if a weaker variant missed it. Without a reference, mixed variant
  results stay "disputed" (ask a human).
- **Intent coverage is measured on the reference** when one is configured: it measures the test suites,
  so mutants are applied to a correct implementation, not to the buggy one.
- **Johnny's Layer 2 push** (shield, MCP proxy, SSE dashboard) merged without dropping anything:
  `kaizentic scan|test|probe|pin|proxy|mcp|serve` forward to `intent_ci`; the root `./kaizentic` launcher
  (identical to `./intent-ci`, which stays) was removed because it collides with the `kaizentic/` package.
  The Andon board is `kaizentic andon`, so it does not take `serve` from his dashboard.
- **Exit codes**: `kaizentic check|all` exit 1 while any clause is violated (Jidoka); Andon items alone do
  not fail the build.
- **Kaizen log**: `decide` and accepted repairs append to `.kaizentic/kaizen.jsonl` for the board.

## Open questions / blockers

- README positioning: Johnny's README presents two layers (spec engine + model-adaptive shield); the
  brief's README order puts intent coverage first. To settle as a team before the 18:15 README pass.

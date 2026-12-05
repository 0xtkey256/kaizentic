# Intent CI

**CI for intent.** Coding agents write the code *and* the tests, so the tests pass by construction.
Intent CI checks the code against the **spec** instead:

1. **Split** the spec into atomic clauses with IDs (S-11.4 …) for spec → code → test traceability.
2. **Formalize** each clause into Hypothesis property tests, **3 independent variants** per clause.
3. **Run** them against one or more implementations. Counterexamples point at the exact clause.
4. **Ambiguity inbox**: when the variants disagree, the clause can be read more than one way, so a human decides; the answer is written back into the spec.
5. **Spec mutation → intent coverage**: mutate a clause (e.g. "ignored" → "considered"), turn it into a behavioural mutant, and measure which test suites notice. Your unit tests vs. Intent CI, as a percentage.

```bash
pip install -e ".[anthropic,semver-example]"
cd examples/semver
intentci split           # spec → .intentci/clauses.json
intentci all             # check + mutation + report → .intentci/report.md
```

SemVer demo output (seed properties and seed mutants, see note below):

```
❓ S-6.1    semver_py=holds  semantic_version_py=disputed
inbox: 1 item(s)
mutants: 22 live, 0 equivalent
  intent       intent coverage 100.0%  (22/22)
  unit_tests   intent coverage 18.2%  (4/22)
```

S-6.1 is a real finding: bumping the patch of `1.0.0-alpha` gives `1.0.1` in python-semver and `1.0.0`
in semantic_version. The paraphrased spec does not say which is right, so Intent CI asks a human:

```bash
intentci decide S-6.1 --keep 3 --note "Patch bump of a pre-release must give a higher version with the same major/minor."
```

## City Hall showcase (YC RFS: AI for City Hall)

`examples/cityhall/` is the product our factory builds: a building-permit checker for a fictional
zoning ordinance (`ordinance.md`), written the way a coding agent writes it, with its own unit tests all green.

```bash
cd examples/cityhall
./demo.sh            # needs ANTHROPIC_API_KEY for step 5 (repair); ./demo.sh --no-llm stops before it
```

| Step | What happens |
| --- | --- |
| 1 | The agent's 8 unit tests pass |
| 2–3 | Intent CI: **A-5, A-6, A-8 violated** with concrete counterexamples (e.g. height exactly 10.0 m rejected; 43 units with 14 spaces approved although 15 are required), **A-3 ambiguous** ("increased by 10%": +10 points or ×1.1?), intent coverage: unit tests 60% vs Intent CI 100% |
| 4 | A human decides A-3 (+10 percentage points); the answer is written into `spec.clarifications.md`, and A-3 now counts as violated |
| 5 | `intentci repair`: the coding model fixes each violated clause; a fix is accepted only if the clause holds and nothing that passed before breaks |
| 6 | Re-check: every clause holds; diffs in `.intentci/repairs/` |

A correct reference checker passes all 8 properties at 1,000 examples each, so every violation above is real.

## Generating properties and mutants with a model

```bash
export ANTHROPIC_API_KEY=...            # or INTENTCI_PROVIDER=openai / ollama
export INTENTCI_MODEL=claude-sonnet-5-5  # optional
intentci formalize --variants 3          # writes properties/test_<clause>__v<k>.py
intentci mutate --generate               # writes mutants/<clause>__m<k>.py, then scores them
```

Every model response is cached in `.intentci/cache`; `INTENTCI_PROVIDER=replay` replays the cache
offline, so a recorded demo runs the same way every time.

> **Note on the seed files.** `examples/semver/properties/` and `examples/semver/mutants/` currently hold
> hand-written seeds (marked `fixture` in each file) so the pipeline runs without an API key. Numbers with
> model-generated properties and mutants will differ. Point `properties` / `mutants` in `intentci.toml`
> at new folders before running `formalize` / `mutate --generate` to keep the two apart.

## Using it on your own project

Create a folder with:

- `api.md` — the functions tests may call on `impl`
- `harness.py` — shared Hypothesis strategies (`__all__`) and optional `probe_inputs()` for mutant equivalence
- `adapters/<name>.py` — one per implementation under test
- `intentci.toml` — paths and the existing test suites to score (see `examples/semver/intentci.toml`)

Japanese specs work too: the rule splitter knows 〜なければならない / 〜てはならない / 〜ことができる.

## Layout

| Path | What |
| --- | --- |
| `intentci/split.py` | rule-based and LLM clause splitting |
| `intentci/formalize.py` | clause → property variants, validated before use |
| `intentci/runner.py` + `pytest_plugin.py` | reference local runner; the contract for the Docker runner is in `CONTRACT.md` |
| `intentci/ambiguity.py` | verdicts, decision inbox, decisions written back to the spec |
| `intentci/mutate.py` | spec mutants, equivalence check, intent coverage |
| `intentci/repair.py` | counterexample-guided repair loop with regression check |
| `intentci/report.py` | `report.json` for the dashboard, `report.md` for PR comments |

SemVer rules in `examples/semver/spec_paraphrase.md` are our own paraphrase of
[Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html) (CC BY 3.0).

MIT License.

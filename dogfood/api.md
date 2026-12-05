# Adapter API: Kaizentic itself

The implementation under test is the `kaizentic` package, imported as `impl` (`import impl`). Every function
takes and returns plain data (str, int, list, dict, None) and never touches the network.

## Test names and clause slugs (clause 5)

- `impl.clause_slug(clause_id: str) -> str` — the clause id with every non-alphanumeric character replaced by
  `_`: `clause_slug("K-1.1") == "K_1_1"`.
- `impl.parse_test_name(name: str) -> tuple[str | None, int | None]` — reads a test function name written
  `test_<slug>__v<variant>__<free text>` and returns `(slug, variant)`:
  `parse_test_name("test_K_1_1__v2__keeps_order") == ("K_1_1", 2)`. A pytest parameter suffix such as `[x]`
  is ignored. A name that does not follow the pattern gives `(None, None)`.

## Rule splitter (clause 7)

- `impl.split_spec(spec_text: str, prefix: str = "S") -> list[dict]` — splits a Markdown spec into clauses with
  the offline rule splitter. Returns one dict per clause, in order:
  `{"id": str, "text": str, "kind": str, "testable": bool}`.
  - Each numbered item `n. ...` of the spec is split into sentences. Every sentence containing a requirement
    keyword (MUST, MUST NOT, SHALL, SHALL NOT, SHOULD, MAY, ...) becomes its own testable clause with id
    `<prefix>-<n>.<k>` (k = 1, 2, ... within the item) and its `text` is exactly that sentence.
    `kind` is `"prohibition"` when the sentence contains MUST NOT (or SHALL NOT / SHOULD NOT), else
    `"requirement"` for MUST / SHALL, else `"permission"` for MAY / SHOULD.
  - Sentences without a keyword are dropped. An item with no keyword sentence at all becomes one clause
    `{"id": "<prefix>-<n>", "text": <whole item>, "kind": "informative", "testable": False}`.
  - Headings (`# ...`) are not clauses.

## Human decisions (clause 6)

- `impl.apply_decisions(prop_files: list[str], decisions: dict[str, int]) -> list[str]` — `prop_files` are
  property file paths named `.../test_<slug>__v<variant>.py` (use `harness.property_file(clause_id, variant)`);
  `decisions` maps a clause id (e.g. `"K-6.1"`, not the slug) to the variant number a human chose. Returns the
  property files that are still run, in their original order.

## Verdicts and the reference implementation (clause 4)

- `impl.verdict(target: dict[int, str], reference: dict[int, str] | None = None) -> dict` — the verdict for one
  clause. `target` maps each variant number to the status its property got on the implementation under test:
  `"passed"`, `"failed"` (found a counterexample), `"error"` (the property itself crashed) or `"skipped"`.
  `reference` maps variant numbers to the statuses the same properties got on the reference implementation, or
  is `None` when no reference is configured. Returns:
  - `"verdict"`: the verdict on the implementation: `"holds"`, `"violated"`, `"disputed"` (variants disagree),
    `"broken"` (a property errored) or `"untested"` (nothing usable ran).
  - `"overall"`: the clause's final state, same values; `"disputed"` there means Andon: a human must decide.
  - `"suspects"`: sorted variant numbers whose property failed (or errored) on the reference.
  - `"counterexamples"`: the counterexamples shown to the user, each a string starting with `"v<variant>: "`.
  A clause is reported violated when `overall == "violated"`.

## Intent coverage (clauses 2 and 3)

- `impl.intent_coverage(base: dict[int, int], mutants: dict[str, dict[int, int]], probes: list[int],
  killed: list[str]) -> dict` — mutation scoring on a tiny implementation with one function
  `f(x) = table.get(x, 0)`. `base` is the real implementation's table; `mutants` maps a mutant id to the table
  of that mutant; `probes` are the probe inputs (each probe calls `f(x)` on the real implementation and on the
  mutant and compares the results); `killed` lists the mutant ids the test suite kills. Returns:
  - `"equivalent"`: sorted ids of mutants judged identical to `base` on every probe input.
  - `"live"`: number of mutants that are not equivalent.
  - `"killed"`: number of live mutants that are killed.
  - `"coverage_pct"`: intent coverage in percent, `100 * killed / live` rounded to one decimal place;
    `None` when there is no live mutant.
  - `"survivors"`: sorted ids of live mutants that are not killed.

## Repair loop (clause 1)

- `impl.repair(clause_id: str, before: dict[str, str], rounds: list[dict[str, str]]) -> dict` — runs Kaizentic's
  repair loop for one violated clause with a scripted coding model. Test names follow
  `test_<slug>__v<variant>__<free text>`; a test belongs to the clause when its slug is `clause_slug(clause_id)`;
  tests of other clauses are the rest of the suite. `before` maps every test name to its status (`"passed"`,
  `"failed"`, `"error"`, `"skipped"`) on the current implementation. `rounds[i]` maps test names to their status
  on the candidate repair the model returns in round `i + 1`. Rounds run in order and stop at the first accepted
  candidate. Returns:
  - `"rounds"`: one dict per round that ran: `{"round": int, "accepted": bool, "clause_fixed": bool,
    "regressions": sorted list of test names that passed in `before` and failed or errored in that round}`.
    `clause_fixed` is True when the round has at least one test of the clause and all of them passed.
  - `"accepted_round"`: number of the accepted round, or `None`.
  - `"implementation_replaced"`: True when an accepted candidate overwrote the implementation.
  - `"fixed"`: True when a round was accepted. If no test of the clause has status `"failed"` in `before`,
    there is nothing to repair: `fixed` is True, `rounds` is empty and the implementation is not replaced.

Shared strategies and helpers live in `harness.py` (`from harness import ...`).

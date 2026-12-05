# Kaizentic contract (spec engine ⇄ runner ⇄ dashboard)

Everything is plain JSON so each part can be swapped. Johnny: the Docker runner only has to honour **section 2**.

## 1. clauses.json (written by `kaizentic split`)

```json
{"schema": "0.1", "spec": "spec.md",
 "clauses": [{"id": "S-11.4", "text": "…", "source": "spec.md#11",
              "kind": "requirement", "testable": true}]}
```

`kind`: requirement | prohibition | permission | definition | informative.

## 2. Runner: run(test_files, adapter, harness_dir, target) → results.json

Inputs:

| Input | Meaning |
| --- | --- |
| `test_files` | pytest files (generated properties, or an existing test suite) |
| `adapter` | path to a python module implementing the target's API (`api.md`); tests import it as `impl` |
| `harness_dir` | folder with `api.md` + `harness.py`; it is the working dir and is on `PYTHONPATH` |
| `target` | a label, e.g. `semver_py` or `semver_py:S-10.4/m1` for a mutant |

The command to run (inside the container, same as `LocalRunner`):

```bash
KAIZENTIC_ADAPTER=/abs/adapter.py \
KAIZENTIC_RESULTS=/abs/out.jsonl \
KAIZENTIC_MAX_EXAMPLES=200 \
PYTHONPATH=/abs/harness_dir:/abs/kaizentic \
python -m pytest -q -p no:cacheprovider -p kaizentic.pytest_plugin <test files…>
```

The plugin appends one JSON line per test to `out.jsonl`. The runner returns:

```json
{"target": "semver_py", "adapter": "adapters/semver_py.py", "runner": "docker", "schema": "0.1",
 "results": [{"test_id": "properties/test_S_6_1__v2.py::test_S_6_1__v2__patch_goes_up_by_one",
              "clause_id": "S_6_1", "variant": 2, "status": "failed",
              "counterexample": "test_S_6_1__v2__patch_goes_up_by_one(v='0.0.0-0')",
              "message": "AssertionError: S-6.1: …", "duration_s": 0.41}]}
```

`status`: passed | failed (the property found a counterexample) | error (the property itself is broken) | skipped.

To plug in a Docker runner, implement a class with `name` and `run(...)` returning `RunResult` (see `kaizentic/runner.py`), then pass it instead of `LocalRunner` in `cli.py::_runner`. Mutation testing calls the runner once per (implementation × mutant × suite), so parallel containers matter most there.

## 3. Test naming

`test_<clause slug>__v<variant>__<free text>`, where the slug is the clause id with non-alphanumerics replaced by `_` (S-11.4 → S_11_4). The runner and the analysis rely on this.

## 4. Outputs in `.kaizentic/` (read by the dashboard)

| File | Content |
| --- | --- |
| `runs/<target>.json` | raw results per implementation (section 2) |
| `verdicts.json` | per clause: verdict per target (holds / violated / disputed / broken / untested), counterexamples, `implementations_disagree` |
| `inbox.json` | clauses that need a human decision, with each variant's reading |
| `coverage.json` | intent coverage per suite: overall %, per clause, surviving mutants |
| `report.json` / `report.md` | everything above; `report.md` is the PR comment |
| `decisions.json` | human answers (`kaizentic decide`) |

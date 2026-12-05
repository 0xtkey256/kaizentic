# Kaizentic in CI

## (a) Use the Action in your repo

Put a Kaizentic project (`kaizentic.toml`, `api.md`, `harness.py`, your adapter, the generated `properties_llm/`
and `mutants_llm/`) in your repo, then add `.github/workflows/kaizentic.yml`:

```yaml
name: Kaizentic
on: [push, pull_request]
permissions:
  contents: read
  pull-requests: write          # one PR comment with the report, updated on every push
jobs:
  kaizentic:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      # if your adapter imports your own package, install it first with the same Python:
      # - uses: actions/setup-python@v5
      #   with: { python-version: "3.12" }
      # - run: pip install -e .
      - uses: 0xtkey256/kaizentic@main
        with:
          working-directory: .  # folder with kaizentic.toml
          # config: kaizentic.toml
          # python-version: "3.12"
          # comment: "true"
```

What it does: `kaizentic all` (a verdict per clause + intent coverage), the report in the job summary and in one
PR comment (marker `<!-- kaizentic -->`), `.kaizentic/` uploaded as the `kaizentic` artifact, and the step fails
with "Line stopped: a clause is violated" when any clause is violated. CI never calls a model: properties and
mutants are generated once on your machine (`kaizentic formalize`, `kaizentic mutate --generate`) and committed.

## (b) Badge for your repo

The Action writes `.kaizentic/badge.json` in shields.io endpoint format. Publish it anywhere public (see the
`badge` job in [`.github/workflows/kaizentic.yml`](../.github/workflows/kaizentic.yml), which force-pushes it
to a `badges` branch), then:

```markdown
[![intent coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/<owner>/<repo>/badges/kaizentic.json)](https://github.com/<owner>/<repo>/actions/workflows/kaizentic.yml)
```

## (c) Our own badge (top of README)

Kaizentic checks Kaizentic: [`dogfood/`](../dogfood) is a Kaizentic project whose implementation under test is
this package.

```markdown
[![intent coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/0xtkey256/kaizentic/badges/kaizentic.json)](https://github.com/0xtkey256/kaizentic/actions/workflows/kaizentic.yml)
```

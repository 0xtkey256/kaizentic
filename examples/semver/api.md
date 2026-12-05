# Adapter API: SemVer

Properties import the implementation under test as `impl` (`import impl`).
Every adapter in `adapters/` implements exactly these functions.

- `impl.parse(s: str) -> dict` — returns
  `{"major": int, "minor": int, "patch": int, "prerelease": list[str], "build": list[str]}`.
  MUST raise `ValueError` when `s` is not a valid SemVer 2.0.0 string.
- `impl.compare(a: str, b: str) -> int` — precedence of valid versions `a` and `b`:
  -1 if a < b, 0 if equal precedence, 1 if a > b.
- `impl.bump(s: str, part: str) -> str` — `part` is "major", "minor" or "patch";
  returns the incremented version string. May raise `NotImplementedError`.

Shared Hypothesis strategies and helpers live in `harness.py`
(`from harness import ...`); prefer them over writing new strategies.

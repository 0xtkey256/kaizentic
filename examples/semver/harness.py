"""Shared Hypothesis strategies + helpers for SemVer properties.

Generated properties may use everything listed in __all__.
"""
from __future__ import annotations

import random

from hypothesis import strategies as st

__all__ = [
    "numeric_ids", "alnum_ids", "prerelease_ids", "build_ids", "cores", "versions",
    "release_versions", "prerelease_versions", "invalid_versions", "version_str", "is_error",
]

_ALNUM = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-"


def version_str(major: int, minor: int, patch: int, pre=(), build=()) -> str:
    """Build a version string, e.g. version_str(1, 2, 3, ["rc", "1"], ["sha"]) -> '1.2.3-rc.1+sha'."""
    s = f"{major}.{minor}.{patch}"
    if pre:
        s += "-" + ".".join(pre)
    if build:
        s += "+" + ".".join(build)
    return s


#: non-negative integer, as a string, no leading zeroes ("0", "7", "123")
numeric_ids = st.integers(min_value=0, max_value=10**6).map(str)

#: identifier with at least one letter or hyphen ("alpha", "x-1", "0a")
alnum_ids = st.text(alphabet=_ALNUM, min_size=1, max_size=8).filter(lambda s: not s.isdigit())

#: one valid pre-release identifier (numeric or alphanumeric)
prerelease_ids = st.one_of(numeric_ids, alnum_ids)

#: one valid build identifier (any non-empty [0-9A-Za-z-], leading zeroes allowed)
build_ids = st.text(alphabet=_ALNUM, min_size=1, max_size=8)

#: (major, minor, patch) tuple of small non-negative ints
cores = st.tuples(*(st.integers(min_value=0, max_value=50) for _ in range(3)))

#: a release version with no pre-release and no build ("1.2.3")
@st.composite
def _release(draw):
    return version_str(*draw(cores))


release_versions = _release()


#: a version that has a pre-release part, maybe build ("1.2.3-rc.1+b")
@st.composite
def _prerelease(draw):
    return version_str(*draw(cores), draw(st.lists(prerelease_ids, min_size=1, max_size=4)),
                       draw(st.lists(build_ids, max_size=2)))


prerelease_versions = _prerelease()


#: any valid SemVer 2.0.0 string
@st.composite
def _any(draw):
    return version_str(*draw(cores), draw(st.lists(prerelease_ids, max_size=4)),
                       draw(st.lists(build_ids, max_size=2)))


versions = _any()

_INVALID_EXAMPLES = [
    "1", "1.2", "1.2.3.4", "01.2.3", "1.02.3", "1.2.03", "-1.2.3", "1.2.3-", "1.2.3+", "1.2.3-01",
    "1.2.3-a..b", "1.2.3+a..b", "1.2.3-a_b", "1.2.3+a_b", "v1.2.3", " 1.2.3", "1.2.3 ", "1.2.3-é",
    "a.b.c", "", "1.2.3-+", "1.2.3+-+",
]

#: strings that are NOT valid SemVer (leading zeroes, empty identifiers, bad chars, wrong arity)
invalid_versions = st.sampled_from(_INVALID_EXAMPLES)


def is_error(fn, *args) -> bool:
    """True if fn(*args) raises ValueError (the adapter's 'invalid input' signal)."""
    try:
        fn(*args)
    except ValueError:
        return True
    return False


def probe_inputs(n: int = 400, seed: int = 0) -> list[tuple[str, tuple]]:
    """Deterministic sample of API calls, used to detect equivalent mutants.
    Covers every invalid example plus structured pairs that differ in one place."""
    rng = random.Random(seed)

    def ident(numeric: bool) -> str:
        if numeric:
            return str(rng.choice([0, 1, 2, 9, 10, 11, 99, 100, rng.randint(0, 1000)]))
        return "".join(rng.choice(_ALNUM) for _ in range(rng.randint(1, 4))) + rng.choice("abz-")

    def pre(k: int) -> list[str]:
        return [ident(rng.random() < 0.5) for _ in range(k)]

    def core() -> list[int]:
        return [rng.randint(0, 12) for _ in range(3)]

    calls: list[tuple[str, tuple]] = [("parse", (bad,)) for bad in _INVALID_EXAMPLES]
    calls += [("parse", (f"1.2.3-0{i}",)) for i in range(3)] + [("parse", ("01.2.3",)), ("parse", ("1.2.3-a.01",))]
    for _ in range(n):
        c, p = core(), pre(rng.choice([0, 1, 2, 3]))
        b = [ident(rng.random() < 0.3) for _ in range(rng.choice([0, 1]))]
        v = version_str(*c, p, b)
        r = rng.random()
        if r < 0.15:
            calls.append(("parse", (v,)))
        elif r < 0.75:
            kind = rng.choice(["last-id", "extra-id", "build", "core", "num-vs-alnum", "release"])
            q, cc, bb = list(p) or pre(1), list(c), list(b)
            if kind == "last-id":
                q2 = q[:-1] + [ident(q[-1].isdigit() if rng.random() < 0.7 else not q[-1].isdigit())]
            elif kind == "extra-id":
                q2 = q + pre(1)
            elif kind == "num-vs-alnum":
                q2 = q[:-1] + [ident(not q[-1].isdigit())]
            elif kind == "release":
                q2 = []
            elif kind == "build":
                q2, bb = q, [ident(False)]
            else:
                q2 = q
                cc[rng.randint(0, 2)] += rng.choice([1, 10])
            a = version_str(*c, q, b)
            other = version_str(*cc, q2, bb)
            calls.append(("compare", (a, other) if rng.random() < 0.5 else (other, a)))
        else:
            calls.append(("bump", (v, rng.choice(["major", "minor", "patch"]))))
    return calls

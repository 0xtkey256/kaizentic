"""Reference SemVer precedence with switches — used by the hand-written seed mutants."""


def _key_id(x, numeric_lexical=False):
    if x.isdigit() and not numeric_lexical:
        return (0, int(x), "")
    return (1, 0, x)


def ref_compare(pa, pb, numeric_lexical=False, numeric_high=False, longer_lower=False,
                prerelease_equal=False, build_counts=False):
    ca, cb = (pa["major"], pa["minor"], pa["patch"]), (pb["major"], pb["minor"], pb["patch"])
    if ca != cb:
        return (ca > cb) - (ca < cb)
    a, b = pa["prerelease"], pb["prerelease"]
    if not prerelease_equal:
        if a and not b:
            return -1
        if b and not a:
            return 1
        for x, y in zip(a, b):
            kx, ky = _key_id(x, numeric_lexical), _key_id(y, numeric_lexical)
            if numeric_high:
                kx, ky = (1 - kx[0],) + kx[1:], (1 - ky[0],) + ky[1:]
            if kx != ky:
                return (kx > ky) - (kx < ky)
        if len(a) != len(b):
            r = (len(a) > len(b)) - (len(a) < len(b))
            return -r if longer_lower else r
    if build_counts and pa["build"] != pb["build"]:
        return (pa["build"] > pb["build"]) - (pa["build"] < pb["build"])
    return 0

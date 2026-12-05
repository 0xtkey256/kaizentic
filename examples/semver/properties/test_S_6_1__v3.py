# Intent CI property for S-6.1 (variant 3) — fixture (hand-written seed)
# Relational angle: a patch bump always yields a higher version with the same major/minor.
import impl, pytest
from hypothesis import given
from harness import versions

@given(versions)
def test_S_6_1__v3__bump_is_higher(v):
    try:
        nv = impl.bump(v, "patch")
    except NotImplementedError:
        pytest.skip("bump not supported")
    a, b = impl.parse(v), impl.parse(nv)
    assert impl.compare(nv, v) == 1, "S-6.1: bumped version must have higher precedence"
    assert (b["major"], b["minor"]) == (a["major"], a["minor"]), "S-6.1: major/minor unchanged"

# Kaizentic property for S-2.1 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given
from harness import cores, version_str

@given(cores)
def test_S_2_1__v1__core_roundtrip(c):
    p = impl.parse(version_str(*c))
    assert (p["major"], p["minor"], p["patch"]) == c, "S-2.1: X.Y.Z must parse to its three integers"

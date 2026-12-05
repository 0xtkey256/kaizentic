# Kaizentic property for S-11.1 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given
from harness import cores, version_str

@given(cores, cores)
def test_S_11_1__v1__numeric_core_order(a, b):
    expected = (a > b) - (a < b)
    assert impl.compare(version_str(*a), version_str(*b)) == expected, "S-11.1: X.Y.Z compared numerically"

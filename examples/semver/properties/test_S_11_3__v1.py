# Intent CI property for S-11.3 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import cores, version_str

@given(cores, st.integers(0, 10**6), st.integers(0, 10**6))
def test_S_11_3__v1__numeric_ids_numeric_order(c, x, y):
    expected = (x > y) - (x < y)
    assert impl.compare(version_str(*c, [str(x)]), version_str(*c, [str(y)])) == expected, \
        "S-11.3: numeric pre-release ids compared numerically"

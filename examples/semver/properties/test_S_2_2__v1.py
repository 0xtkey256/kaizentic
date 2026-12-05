# Kaizentic property for S-2.2 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import cores, is_error

@given(cores, st.integers(0, 2), st.integers(1, 3))
def test_S_2_2__v1__leading_zero_rejected(c, pos, zeros):
    parts = [str(x) for x in c]
    parts[pos] = "0" * zeros + parts[pos]
    assert is_error(impl.parse, ".".join(parts)), "S-2.2: leading zeroes in X.Y.Z must be rejected"

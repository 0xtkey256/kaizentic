# Kaizentic property for S-9.4 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import release_versions, is_error

@given(release_versions, st.integers(0, 999))
def test_S_9_4__v1__numeric_leading_zero_rejected(v, n):
    assert is_error(impl.parse, f"{v}-0{n}"), "S-9.4: numeric pre-release ids must not have leading zeroes"

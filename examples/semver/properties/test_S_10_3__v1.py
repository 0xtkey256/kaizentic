# Kaizentic property for S-10.3 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import versions, is_error

@given(versions.map(lambda v: v.split("+")[0]), st.sampled_from(["+", "+.a", "+a.", "+a..b"]))
def test_S_10_3__v1__empty_build_ids_rejected(v, suffix):
    assert is_error(impl.parse, v + suffix), "S-10.3: empty build identifiers must be rejected"

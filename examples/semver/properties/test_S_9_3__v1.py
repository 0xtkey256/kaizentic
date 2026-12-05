# Kaizentic property for S-9.3 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import release_versions, is_error

@given(release_versions, st.sampled_from(["-", "-.a", "-a.", "-a..b"]))
def test_S_9_3__v1__empty_ids_rejected(v, suffix):
    assert is_error(impl.parse, v + suffix), "S-9.3: empty pre-release identifiers must be rejected"

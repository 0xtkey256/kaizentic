# Kaizentic property for S-9.2 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import release_versions, is_error

@given(release_versions, st.sampled_from(list("_~!@#$%^&*=/\\é ")))
def test_S_9_2__v1__bad_chars_rejected(v, ch):
    assert is_error(impl.parse, f"{v}-a{ch}b"), "S-9.2: pre-release ids allow only [0-9A-Za-z-]"

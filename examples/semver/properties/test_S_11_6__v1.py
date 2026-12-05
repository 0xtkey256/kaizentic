# Intent CI property for S-11.6 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import cores, prerelease_ids, version_str

@given(cores, st.lists(prerelease_ids, min_size=1, max_size=3), st.lists(prerelease_ids, min_size=1, max_size=2))
def test_S_11_6__v1__longer_is_higher(c, pre, extra):
    assert impl.compare(version_str(*c, pre + extra), version_str(*c, pre)) == 1, \
        "S-11.6: more fields > fewer when preceding are equal"

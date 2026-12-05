# Intent CI property for S-11.2 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import cores, prerelease_ids, version_str

@given(cores, st.lists(prerelease_ids, min_size=1, max_size=3))
def test_S_11_2__v1__prerelease_lower(c, pre):
    assert impl.compare(version_str(*c, pre), version_str(*c)) == -1, "S-11.2: pre-release < release"

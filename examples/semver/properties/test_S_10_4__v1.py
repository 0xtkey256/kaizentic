# Intent CI property for S-10.4 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import versions, build_ids

@given(versions.map(lambda v: v.split("+")[0]), st.lists(build_ids, min_size=1, max_size=2),
       st.lists(build_ids, min_size=1, max_size=2))
def test_S_10_4__v1__build_ignored(v, b1, b2):
    assert impl.compare(v + "+" + ".".join(b1), v + "+" + ".".join(b2)) == 0, \
        "S-10.4: build metadata must be ignored for precedence"

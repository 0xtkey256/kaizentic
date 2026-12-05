# Kaizentic property for S-11.5 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given
from harness import cores, numeric_ids, alnum_ids, version_str

@given(cores, numeric_ids, alnum_ids)
def test_S_11_5__v1__numeric_below_alnum(c, n, a):
    assert impl.compare(version_str(*c, [n]), version_str(*c, [a])) == -1, "S-11.5: numeric < non-numeric"

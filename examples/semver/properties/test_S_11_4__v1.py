# Intent CI property for S-11.4 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given
from harness import cores, alnum_ids, version_str

@given(cores, alnum_ids, alnum_ids)
def test_S_11_4__v1__ascii_order(c, x, y):
    expected = (x > y) - (x < y)
    assert impl.compare(version_str(*c, [x]), version_str(*c, [y])) == expected, \
        "S-11.4: alphanumeric ids compared in ASCII order"

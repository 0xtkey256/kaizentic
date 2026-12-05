# Kaizentic property for A-6.1 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import safe_apps, with_, violations_of

LIMIT = {"R1": 10.0, "R2": 20.0}

@given(safe_apps, st.data())
def test_A_6_1__v1__height_limit(app, data):
    if app["zone"] == "C":
        h = data.draw(st.floats(0, 200))
        assert "A-6" not in violations_of(impl.review(with_(app, height_m=h))), "A-6.1: no height limit in C"
        return
    lim = LIMIT[app["zone"]]
    h = data.draw(st.one_of(st.sampled_from([lim - 0.1, lim, lim + 0.1]), st.floats(0, 40)))
    a = with_(app, height_m=h)
    assert ("A-6" in violations_of(impl.review(a))) == (h > lim), \
        f"A-6.1: height {h} m in {a['zone']} must be flagged iff above {lim} m"

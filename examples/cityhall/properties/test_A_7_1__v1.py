# Intent CI property for A-7.1 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import safe_apps, with_, violations_of

setbacks = st.one_of(st.sampled_from([0.0, 0.99, 1.0, 1.01]), st.floats(0, 5))

@given(safe_apps, setbacks, setbacks)
def test_A_7_1__v1__r1_setbacks(app, front, side):
    a = with_(app, zone="R1", setback_front_m=front, setback_side_m=side)
    short = front < 1.0 or side < 1.0
    assert ("A-7" in violations_of(impl.review(a))) == short, \
        f"A-7.1: R1 setbacks front={front} side={side} must be flagged iff either is under 1.0 m"

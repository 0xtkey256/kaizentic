# Kaizentic property for A-8.1 (variant 1) — fixture (hand-written seed)
import math
import impl
from hypothesis import given, strategies as st
from harness import safe_apps, with_, violations_of

@given(safe_apps, st.integers(0, 60), st.integers(0, 30))
def test_A_8_1__v1__parking_per_3_units(app, units, spaces):
    a = with_(app, use="apartment", dwelling_units=units, parking_spaces=spaces)
    short = units > 10 and spaces < math.ceil(units / 3)
    assert ("A-8" in violations_of(impl.review(a))) == short, \
        f"A-8.1: {units} units need {math.ceil(units / 3) if units > 10 else 0} spaces (rounded up), got {spaces}"

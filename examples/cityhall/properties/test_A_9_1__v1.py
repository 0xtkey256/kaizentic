# Intent CI property for A-9.1 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import safe_apps, with_

@given(safe_apps, st.fixed_dictionaries({
    "footprint_m2": st.integers(0, 2000), "floor_area_m2": st.integers(0, 8000),
    "height_m": st.floats(0, 40), "road_width_m": st.floats(1, 20), "corner_lot": st.booleans(),
    "setback_front_m": st.floats(0, 3), "dwelling_units": st.integers(0, 40), "parking_spaces": st.integers(0, 20)}))
def test_A_9_1__v1__approved_iff_no_violation(app, changes):
    r = impl.review(with_(app, **changes))
    assert r["approved"] == (len(r["violations"]) == 0), "A-9.1: approved iff no violations"

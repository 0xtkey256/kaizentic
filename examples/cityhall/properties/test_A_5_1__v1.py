# Intent CI property for A-5.1 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import safe_apps, with_, violations_of

K = {"R1": 4, "R2": 4, "C": 6}   # 40% / 60% per metre of road width

@given(safe_apps, st.integers(10, 119), st.data())
def test_A_5_1__v1__narrow_road_cap(app, road10, data):
    lot = app["lot_area_m2"]
    fa = data.draw(st.integers(0, 5 * lot))
    a = with_(app, floor_area_m2=fa, road_width_m=road10 / 10)
    over = fa * 100 > road10 * K[a["zone"]] * lot      # ratio > width * k
    assert ("A-5" in violations_of(impl.review(a))) == over, \
        f"A-5.1: road {road10 / 10} m in {a['zone']}: cap is {road10 * K[a['zone']]}% of lot area"

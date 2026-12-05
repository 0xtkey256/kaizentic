# Intent CI property for A-4.1 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import safe_apps, with_, violations_of

FAR = {"R1": 100, "R2": 200, "C": 400}

@given(safe_apps, st.data())
def test_A_4_1__v1__far_limit(app, data):
    lot = app["lot_area_m2"]
    fa = data.draw(st.integers(0, 5 * lot))
    a = with_(app, floor_area_m2=fa, road_width_m=16.0)   # wide road: Article 5 does not apply
    over = fa * 100 > FAR[a["zone"]] * lot
    assert ("A-4" in violations_of(impl.review(a))) == over, \
        f"A-4.1: floor area ratio {fa}/{lot} in {a['zone']} must be flagged iff above {FAR[a['zone']]}%"

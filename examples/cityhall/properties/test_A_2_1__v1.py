# Kaizentic property for A-2.1 (variant 1) — fixture (hand-written seed)
import impl
from hypothesis import given, strategies as st
from harness import safe_apps, with_, violations_of

LIMIT = {"R1": 50, "R2": 60, "C": 80}

@given(safe_apps, st.data())
def test_A_2_1__v1__coverage_limit(app, data):
    lot = app["lot_area_m2"]
    fp = data.draw(st.integers(0, lot))
    a = with_(app, footprint_m2=fp, floor_area_m2=fp, corner_lot=False)
    over = fp * 100 > LIMIT[a["zone"]] * lot
    assert ("A-2" in violations_of(impl.review(a))) == over, \
        f"A-2.1: coverage {fp}/{lot} in {a['zone']} must be flagged iff above {LIMIT[a['zone']]}%"

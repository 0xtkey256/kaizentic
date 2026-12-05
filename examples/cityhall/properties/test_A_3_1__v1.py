# Kaizentic property for A-3.1 (variant 1) — fixture (hand-written seed)
# Reading: "increased by 10%" = 10 percentage points (R1 50% -> 60%).
import impl
from hypothesis import given, strategies as st
from harness import safe_apps, with_, violations_of

LIMIT = {"R1": 50, "R2": 60, "C": 80}

@given(safe_apps, st.data())
def test_A_3_1__v1__corner_adds_10_points(app, data):
    lot = app["lot_area_m2"]
    fp = data.draw(st.integers(0, lot))
    a = with_(app, footprint_m2=fp, floor_area_m2=fp, corner_lot=True)
    over = fp * 100 > (LIMIT[a["zone"]] + 10) * lot
    assert ("A-2" in violations_of(impl.review(a))) == over, \
        f"A-3.1: corner lot limit in {a['zone']} must be {LIMIT[a['zone']] + 10}%"

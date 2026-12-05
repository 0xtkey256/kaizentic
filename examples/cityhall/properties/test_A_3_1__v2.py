# Kaizentic property for A-3.1 (variant 2) — fixture (hand-written seed)
# Reading: "increased by 10%" = 10% of the limit itself (R1 50% -> 55%).
import impl
from hypothesis import given, strategies as st
from harness import safe_apps, with_, violations_of

LIMIT = {"R1": 50, "R2": 60, "C": 80}

@given(safe_apps, st.data())
def test_A_3_1__v2__corner_times_1_1(app, data):
    lot = app["lot_area_m2"]
    fp = data.draw(st.integers(0, lot))
    a = with_(app, footprint_m2=fp, floor_area_m2=fp, corner_lot=True)
    over = fp * 1000 > LIMIT[a["zone"]] * 11 * lot
    assert ("A-2" in violations_of(impl.review(a))) == over, \
        f"A-3.1: corner lot limit in {a['zone']} must be {LIMIT[a['zone']] * 1.1:.0f}%"

# Kaizentic property for A-3.1 (variant 3) — fixture (hand-written seed)
# Relational: a corner lot is never treated more strictly than the same lot without a corner.
import impl
from hypothesis import given, strategies as st
from harness import safe_apps, with_, violations_of

@given(safe_apps, st.data())
def test_A_3_1__v3__corner_never_stricter(app, data):
    lot = app["lot_area_m2"]
    fp = data.draw(st.integers(0, lot))
    plain = with_(app, footprint_m2=fp, floor_area_m2=fp, corner_lot=False)
    corner = with_(plain, corner_lot=True)
    if "A-2" not in violations_of(impl.review(plain)):
        assert "A-2" not in violations_of(impl.review(corner)), "A-3.1: corner lot must not be stricter"

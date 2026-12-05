import pytest

import impl


def base(**overrides):
    """An application far inside every limit, in the given zone."""
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 200,      # 20% coverage
        "floor_area_m2": 300,     # 30% FAR
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 5.0,
        "setback_side_m": 5.0,
        "use": "house",
        "dwelling_units": 1,
        "parking_spaces": 1,
    }
    app.update(overrides)
    return app


def viol(app):
    return impl.review(app)["violations"]


# ---------- Article 9 / baseline ----------

@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_safe_app_approved(zone):
    r = impl.review(base(zone=zone))
    assert r == {"approved": True, "violations": []}


def test_approved_false_iff_violations():
    r = impl.review(base(footprint_m2=900))
    assert r["approved"] is False
    assert r["violations"] == ["A-2"]


# ---------- Article 2: coverage ----------

@pytest.mark.parametrize("zone,limit", [("R1", 50), ("R2", 60), ("C", 80)])
def test_coverage_at_limit_ok(zone, limit):
    assert "A-2" not in viol(base(zone=zone, footprint_m2=limit * 10))


@pytest.mark.parametrize("zone,limit", [("R1", 50), ("R2", 60), ("C", 80)])
def test_coverage_over_limit(zone, limit):
    assert viol(base(zone=zone, footprint_m2=limit * 10 + 1)) == ["A-2"]


# ---------- Article 3: corner lot ----------

@pytest.mark.parametrize("zone,limit", [("R1", 50), ("R2", 60), ("C", 80)])
def test_corner_lot_relaxes_coverage(zone, limit):
    # slightly over the base limit, still within the raised limit
    app = base(zone=zone, footprint_m2=limit * 10 + 40, corner_lot=True)
    assert "A-2" not in viol(app)
    app["corner_lot"] = False
    assert "A-2" in viol(app)


@pytest.mark.parametrize("zone,limit", [("R1", 50), ("R2", 60), ("C", 80)])
def test_corner_lot_still_limited(zone, limit):
    app = base(zone=zone, footprint_m2=(limit + 10) * 10 + 1, corner_lot=True)
    assert viol(app) == ["A-2"]


# ---------- Article 4: FAR ----------

@pytest.mark.parametrize("zone,limit", [("R1", 100), ("R2", 200), ("C", 400)])
def test_far_at_limit_ok(zone, limit):
    assert "A-4" not in viol(base(zone=zone, floor_area_m2=limit * 10))


@pytest.mark.parametrize("zone,limit", [("R1", 100), ("R2", 200), ("C", 400)])
def test_far_over_limit(zone, limit):
    assert viol(base(zone=zone, floor_area_m2=limit * 10 + 1)) == ["A-4"]


# ---------- Article 5: narrow road ----------

@pytest.mark.parametrize("zone,factor", [("R1", 40), ("R2", 40), ("C", 60)])
def test_narrow_road_cap(zone, factor):
    # road 2 m -> cap = 2 * factor %
    cap_pct = 2 * factor
    ok = base(zone=zone, road_width_m=2.0, floor_area_m2=cap_pct * 10)
    assert "A-5" not in viol(ok)
    bad = base(zone=zone, road_width_m=2.0, floor_area_m2=cap_pct * 10 + 1)
    assert viol(bad) == ["A-5"]


def test_road_12m_or_wider_no_cap():
    # R1: 12 * 40% = 480% would not matter anyway; use C: 12*60%=720% > 400%
    # but check that road >= 12 doesn't apply A-5 to an app near the FAR limit
    app = base(zone="R2", road_width_m=12.0, floor_area_m2=2000)
    assert viol(app) == []


def test_road_just_under_12_applies():
    # R2, road 11.5 -> cap 460% (> 200%), so only A-4 matters
    app = base(zone="R2", road_width_m=11.5, floor_area_m2=2000)
    assert viol(app) == []
    # R1, road 2.5 -> cap 100% exactly
    assert viol(base(road_width_m=2.5, floor_area_m2=1000)) == []
    assert viol(base(road_width_m=2.5, floor_area_m2=1001)) == ["A-4", "A-5"]


def test_decimal_road_width_exact():
    # 4.1 m * 40% = 164% exactly
    assert viol(base(road_width_m=4.1, floor_area_m2=640)) == []
    assert viol(base(zone="R2", road_width_m=4.1, floor_area_m2=1640)) == []
    assert viol(base(zone="R2", road_width_m=4.1, floor_area_m2=1641)) == ["A-5"]


# ---------- Article 6: height ----------

@pytest.mark.parametrize("zone,limit", [("R1", 10.0), ("R2", 20.0)])
def test_height(zone, limit):
    assert "A-6" not in viol(base(zone=zone, height_m=limit))
    assert viol(base(zone=zone, height_m=limit + 0.1)) == ["A-6"]


def test_no_height_limit_in_c():
    assert viol(base(zone="C", height_m=100.0)) == []


# ---------- Article 7: setbacks ----------

def test_r1_setbacks_at_minimum_ok():
    assert viol(base(setback_front_m=1.0, setback_side_m=1.0)) == []


@pytest.mark.parametrize("front,side", [(0.9, 5.0), (5.0, 0.9), (0.0, 0.0)])
def test_r1_setback_violation(front, side):
    assert viol(base(setback_front_m=front, setback_side_m=side)) == ["A-7"]


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_setbacks_only_in_r1(zone):
    assert viol(base(zone=zone, setback_front_m=0.0, setback_side_m=0.0)) == []


# ---------- Article 8: parking ----------

def test_apartment_10_units_no_requirement():
    app = base(zone="R2", use="apartment", dwelling_units=10, parking_spaces=0)
    assert viol(app) == []


@pytest.mark.parametrize("units,required", [(11, 4), (12, 4), (13, 5), (30, 10)])
def test_apartment_parking_rounded_up(units, required):
    ok = base(zone="R2", use="apartment", dwelling_units=units,
              parking_spaces=required)
    assert viol(ok) == []
    bad = dict(ok, parking_spaces=required - 1)
    assert viol(bad) == ["A-8"]


def test_parking_only_for_apartments():
    app = base(zone="C", use="office", dwelling_units=20, parking_spaces=0)
    assert viol(app) == []


# ---------- multiple violations ----------

def test_multiple_violations_listed_in_order():
    app = base(
        footprint_m2=600, floor_area_m2=1100, road_width_m=2.0,
        height_m=11.0, setback_front_m=0.5, use="apartment",
        dwelling_units=12, parking_spaces=0,
    )
    r = impl.review(app)
    assert r["approved"] is False
    assert r["violations"] == ["A-2", "A-4", "A-5", "A-6", "A-7", "A-8"]

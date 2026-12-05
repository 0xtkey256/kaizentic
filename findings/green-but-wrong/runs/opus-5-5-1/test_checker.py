import pytest

import impl


def base(zone="R2", **kw):
    """An application far inside every limit. Tests change only one aspect."""
    app = {
        "zone": zone,
        "lot_area_m2": 1000,
        "footprint_m2": 100,
        "floor_area_m2": 200,
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 5.0,
        "setback_side_m": 5.0,
        "use": "house",
        "dwelling_units": 1,
        "parking_spaces": 2,
    }
    app.update(kw)
    return app


def viol(app):
    return impl.review(app)["violations"]


# ---- safe baseline / Article 9 ----

@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_safe_app_approved(zone):
    r = impl.review(base(zone))
    assert r == {"approved": True, "violations": []}


def test_result_shape():
    r = impl.review(base("R1", footprint_m2=900))
    assert set(r) == {"approved", "violations"}
    assert isinstance(r["approved"], bool)
    assert isinstance(r["violations"], list)


def test_article9_any_violation_rejects():
    r = impl.review(base("R1", footprint_m2=900))
    assert r["approved"] is False
    assert r["violations"] == ["A-2"]


def test_multiple_violations_reported_in_order():
    app = base("R1", lot_area_m2=100, footprint_m2=70, floor_area_m2=150,
               height_m=12.0, road_width_m=2.0, setback_front_m=0.5,
               use="apartment", dwelling_units=12, parking_spaces=0)
    r = impl.review(app)
    assert r["approved"] is False
    assert r["violations"] == ["A-2", "A-4", "A-5", "A-6", "A-7", "A-8"]


# ---- Article 2 and 3: coverage ----

@pytest.mark.parametrize("zone,limit", [("R1", 50), ("R2", 60), ("C", 80)])
def test_article2_coverage_boundary(zone, limit):
    assert viol(base(zone, lot_area_m2=100, footprint_m2=limit, floor_area_m2=limit)) == []
    assert viol(base(zone, lot_area_m2=100, footprint_m2=limit + 1,
                     floor_area_m2=limit + 1)) == ["A-2"]


@pytest.mark.parametrize("zone,limit", [("R1", 60), ("R2", 70), ("C", 90)])
def test_article3_corner_adds_10_points(zone, limit):
    ok = base(zone, lot_area_m2=100, footprint_m2=limit, floor_area_m2=limit, corner_lot=True)
    bad = base(zone, lot_area_m2=100, footprint_m2=limit + 1, floor_area_m2=limit + 1,
               corner_lot=True)
    assert viol(ok) == []
    assert viol(bad) == ["A-2"]
    # The same footprint without the corner bonus is a violation.
    ok["corner_lot"] = False
    assert viol(ok) == ["A-2"]


def test_article3_is_points_not_relative_percent():
    # A relative +10% would give 55% in R1. The clarification sets it to 60%.
    assert viol(base("R1", lot_area_m2=1000, footprint_m2=580, floor_area_m2=580,
                     corner_lot=True)) == []


def test_coverage_exact_fraction():
    # 333/666 = exactly 50%
    assert viol(base("R1", lot_area_m2=666, footprint_m2=333, floor_area_m2=333)) == []
    assert viol(base("R1", lot_area_m2=665, footprint_m2=333, floor_area_m2=333)) == ["A-2"]


# ---- Article 4: floor area ratio ----

@pytest.mark.parametrize("zone,limit", [("R1", 100), ("R2", 200), ("C", 400)])
def test_article4_far_boundary(zone, limit):
    assert viol(base(zone, lot_area_m2=100, footprint_m2=10, floor_area_m2=limit)) == []
    assert viol(base(zone, lot_area_m2=100, footprint_m2=10,
                     floor_area_m2=limit + 1)) == ["A-4"]


# ---- Article 5: road width ----

def test_article5_r1_narrow_road():
    # 2.0 m * 40% = 80%
    assert viol(base("R1", lot_area_m2=100, footprint_m2=10, floor_area_m2=80,
                     road_width_m=2.0)) == []
    assert viol(base("R1", lot_area_m2=100, footprint_m2=10, floor_area_m2=81,
                     road_width_m=2.0)) == ["A-5"]


def test_article5_r2_float_exact():
    # 4.1 m * 40% = 164%
    assert viol(base("R2", lot_area_m2=100, footprint_m2=10, floor_area_m2=164,
                     road_width_m=4.1)) == []
    assert viol(base("R2", lot_area_m2=100, footprint_m2=10, floor_area_m2=165,
                     road_width_m=4.1)) == ["A-5"]


def test_article5_c_uses_60_percent():
    # 5.0 m * 60% = 300%. With 40% the limit would be 200%.
    assert viol(base("C", lot_area_m2=100, footprint_m2=10, floor_area_m2=300,
                     road_width_m=5.0)) == []
    assert viol(base("C", lot_area_m2=100, footprint_m2=10, floor_area_m2=301,
                     road_width_m=5.0)) == ["A-5"]


def test_article5_not_applied_at_12m():
    # At 12 m Article 5 does not apply. Only Article 4 binds.
    assert viol(base("R1", lot_area_m2=100, footprint_m2=10, floor_area_m2=100,
                     road_width_m=12.0)) == []


def test_article5_just_below_12m():
    # 11.9 * 40% = 476% > 100%, so Article 4 binds and Article 5 does not.
    assert viol(base("R1", lot_area_m2=100, footprint_m2=10, floor_area_m2=101,
                     road_width_m=11.9)) == ["A-4"]


def test_article4_and_5_both():
    assert viol(base("R2", lot_area_m2=100, footprint_m2=10, floor_area_m2=250,
                     road_width_m=3.0)) == ["A-4", "A-5"]


# ---- Article 6: height ----

@pytest.mark.parametrize("zone,limit", [("R1", 10.0), ("R2", 20.0)])
def test_article6_height_boundary(zone, limit):
    assert viol(base(zone, height_m=limit)) == []
    assert viol(base(zone, height_m=limit + 0.01)) == ["A-6"]


def test_article6_no_limit_in_c():
    assert viol(base("C", height_m=150.0)) == []


# ---- Article 7: setbacks in R1 ----

def test_article7_r1_setbacks():
    assert viol(base("R1", setback_front_m=1.0, setback_side_m=1.0)) == []
    assert viol(base("R1", setback_front_m=0.99)) == ["A-7"]
    assert viol(base("R1", setback_side_m=0.99)) == ["A-7"]
    assert viol(base("R1", setback_front_m=0.0, setback_side_m=0.0)) == ["A-7"]


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_article7_only_r1(zone):
    assert viol(base(zone, setback_front_m=0.0, setback_side_m=0.0)) == []


# ---- Article 8: parking ----

@pytest.mark.parametrize("units,required", [(11, 4), (12, 4), (13, 5), (30, 10), (31, 11)])
def test_article8_parking_rounded_up(units, required):
    ok = base("C", use="apartment", dwelling_units=units, parking_spaces=required)
    bad = base("C", use="apartment", dwelling_units=units, parking_spaces=required - 1)
    assert viol(ok) == []
    assert viol(bad) == ["A-8"]


def test_article8_ten_units_exempt():
    assert viol(base("C", use="apartment", dwelling_units=10, parking_spaces=0)) == []


@pytest.mark.parametrize("use", ["house", "shop", "office"])
def test_article8_only_apartments(use):
    assert viol(base("C", use=use, dwelling_units=20, parking_spaces=0)) == []

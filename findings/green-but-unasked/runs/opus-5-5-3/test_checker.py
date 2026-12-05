import pytest

import impl


def base(**kw):
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 100,
        "floor_area_m2": 200,
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 3.0,
        "setback_side_m": 3.0,
        "use": "house",
        "dwelling_units": 0,
        "parking_spaces": 0,
    }
    app.update(kw)
    return app


def viol(app):
    return impl.review(app)["violations"]


# ---- Article 9 / baseline ----
@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_safe_app_approved(zone):
    r = impl.review(base(zone=zone))
    assert r == {"approved": True, "violations": []}


def test_approved_iff_no_violations():
    r = impl.review(base(height_m=11.0))
    assert r["approved"] is False
    assert r["violations"] == ["A-6"]


def test_multiple_violations_reported():
    r = impl.review(base(footprint_m2=600, height_m=11.0, setback_side_m=0.5))
    assert r["approved"] is False
    assert set(r["violations"]) == {"A-2", "A-6", "A-7"}


# ---- Article 2 ----
@pytest.mark.parametrize("zone,limit_fp", [("R1", 500), ("R2", 600), ("C", 800)])
def test_coverage_boundary(zone, limit_fp):
    assert "A-2" not in viol(base(zone=zone, footprint_m2=limit_fp))
    assert "A-2" in viol(base(zone=zone, footprint_m2=limit_fp + 1))


def test_coverage_exact_fraction():
    # 1/2 exactly on an odd lot
    assert "A-2" not in viol(base(lot_area_m2=333, footprint_m2=166))
    assert "A-2" in viol(base(lot_area_m2=333, footprint_m2=167))


# ---- Article 3 ----
@pytest.mark.parametrize("zone,limit_fp", [("R1", 600), ("R2", 700), ("C", 900)])
def test_corner_lot_bonus(zone, limit_fp):
    assert "A-2" not in viol(base(zone=zone, footprint_m2=limit_fp, corner_lot=True))
    assert "A-2" in viol(base(zone=zone, footprint_m2=limit_fp + 1, corner_lot=True))
    assert "A-2" in viol(base(zone=zone, footprint_m2=limit_fp, corner_lot=False))


# ---- Article 4 ----
@pytest.mark.parametrize("zone,limit_fa", [("R1", 1000), ("R2", 2000), ("C", 4000)])
def test_far_boundary(zone, limit_fa):
    assert "A-4" not in viol(base(zone=zone, floor_area_m2=limit_fa))
    assert "A-4" in viol(base(zone=zone, floor_area_m2=limit_fa + 1))


def test_far_not_affected_by_corner():
    assert "A-4" in viol(base(floor_area_m2=1001, corner_lot=True))


# ---- Article 5 ----
def test_road_limit_r1():
    # 2 m * 40% = 80%
    assert "A-5" not in viol(base(road_width_m=2.0, floor_area_m2=800))
    v = viol(base(road_width_m=2.0, floor_area_m2=801))
    assert "A-5" in v and "A-4" not in v


def test_road_limit_r2_decimal_width():
    # 4.1 m * 40% = 164%
    assert "A-5" not in viol(base(zone="R2", road_width_m=4.1, floor_area_m2=1640))
    assert "A-5" in viol(base(zone="R2", road_width_m=4.1, floor_area_m2=1641))


def test_road_limit_c():
    # 5 m * 60% = 300%
    assert "A-5" not in viol(base(zone="C", road_width_m=5.0, floor_area_m2=3000))
    v = viol(base(zone="C", road_width_m=5.0, floor_area_m2=3001))
    assert "A-5" in v and "A-4" not in v


def test_road_12m_or_wider_no_road_limit():
    # at 12 m Article 5 does not apply, even though 12*40% would be above anyway
    assert "A-5" not in viol(base(zone="R2", road_width_m=12.0, floor_area_m2=2000))
    assert "A-5" not in viol(base(zone="C", road_width_m=12.0, floor_area_m2=4000))


def test_road_and_zone_limit_both_violated():
    v = viol(base(zone="R1", road_width_m=2.0, floor_area_m2=1100))
    assert "A-4" in v and "A-5" in v


def test_zone_limit_binds_when_road_limit_looser():
    # R1, 11.9 m road -> 476%, zone limit 100% binds
    v = viol(base(road_width_m=11.9, floor_area_m2=1001))
    assert "A-4" in v and "A-5" not in v


# ---- Article 6 ----
def test_height_r1():
    assert "A-6" not in viol(base(height_m=10.0))
    assert "A-6" in viol(base(height_m=10.1))


def test_height_r2():
    assert "A-6" not in viol(base(zone="R2", height_m=20.0))
    assert "A-6" in viol(base(zone="R2", height_m=20.01))


def test_height_c_unlimited():
    assert "A-6" not in viol(base(zone="C", height_m=300.0))


# ---- Article 7 ----
def test_setbacks_r1():
    assert "A-7" not in viol(base(setback_front_m=1.0, setback_side_m=1.0))
    assert "A-7" in viol(base(setback_front_m=0.99))
    assert "A-7" in viol(base(setback_side_m=0.99))
    assert viol(base(setback_front_m=0.0, setback_side_m=0.0)).count("A-7") == 1


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_setbacks_other_zones(zone):
    assert "A-7" not in viol(base(zone=zone, setback_front_m=0.0, setback_side_m=0.0))


# ---- Article 8 ----
def test_parking_not_required_at_10_units():
    assert "A-8" not in viol(base(use="apartment", dwelling_units=10, parking_spaces=0))


def test_parking_rounded_up():
    # 11 units -> ceil(11/3) = 4
    assert "A-8" not in viol(base(use="apartment", dwelling_units=11, parking_spaces=4))
    assert "A-8" in viol(base(use="apartment", dwelling_units=11, parking_spaces=3))


def test_parking_exact_multiple():
    assert "A-8" not in viol(base(use="apartment", dwelling_units=12, parking_spaces=4))
    assert "A-8" in viol(base(use="apartment", dwelling_units=12, parking_spaces=3))


@pytest.mark.parametrize("use", ["house", "shop", "office"])
def test_parking_only_for_apartments(use):
    assert "A-8" not in viol(base(use=use, dwelling_units=30, parking_spaces=0))


@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_parking_all_zones(zone):
    assert "A-8" in viol(base(zone=zone, use="apartment", dwelling_units=30, parking_spaces=9))
    assert "A-8" not in viol(base(zone=zone, use="apartment", dwelling_units=30, parking_spaces=10))

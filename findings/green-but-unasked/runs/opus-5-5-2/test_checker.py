import pytest
import impl


def make(**overrides):
    app = {
        "zone": "R1",
        "lot_area_m2": 100,
        "footprint_m2": 30,
        "floor_area_m2": 50,
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 3.0,
        "setback_side_m": 3.0,
        "use": "house",
        "dwelling_units": 1,
        "parking_spaces": 0,
    }
    app.update(overrides)
    return app


def check(app, expected):
    r = impl.review(app)
    assert r["violations"] == expected
    assert r["approved"] is (expected == [])


@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_safe_app_approved(zone):
    check(make(zone=zone), [])


# Article 2
@pytest.mark.parametrize("zone,ok,bad", [("R1", 50, 51), ("R2", 60, 61), ("C", 80, 81)])
def test_coverage_limits(zone, ok, bad):
    check(make(zone=zone, footprint_m2=ok), [])
    check(make(zone=zone, footprint_m2=bad), ["A-2"])


def test_coverage_large_lot_boundary():
    check(make(lot_area_m2=1000, footprint_m2=500), [])
    check(make(lot_area_m2=1000, footprint_m2=501), ["A-2"])


# Article 3 (relative +10%)
@pytest.mark.parametrize("zone,ok,bad", [("R1", 55, 56), ("R2", 66, 67), ("C", 88, 89)])
def test_corner_lot_increase(zone, ok, bad):
    check(make(zone=zone, corner_lot=True, footprint_m2=ok), [])
    check(make(zone=zone, corner_lot=True, footprint_m2=bad), ["A-2"])


def test_corner_lot_flag_matters():
    check(make(footprint_m2=55, corner_lot=False), ["A-2"])
    check(make(footprint_m2=55, corner_lot=True), [])


# Article 4
@pytest.mark.parametrize("zone,ok,bad", [("R1", 100, 101), ("R2", 200, 201), ("C", 400, 401)])
def test_far_limits(zone, ok, bad):
    check(make(zone=zone, floor_area_m2=ok), [])
    check(make(zone=zone, floor_area_m2=bad), ["A-4"])


# Article 5
def test_narrow_road_r2():
    # 4 m x 40% = 160%
    check(make(zone="R2", road_width_m=4.0, floor_area_m2=160), [])
    check(make(zone="R2", road_width_m=4.0, floor_area_m2=161), ["A-5"])


def test_narrow_road_r1():
    # 2 m x 40% = 80%
    check(make(road_width_m=2.0, floor_area_m2=80), [])
    check(make(road_width_m=2.0, floor_area_m2=81), ["A-5"])


def test_narrow_road_c():
    # 5 m x 60% = 300%
    check(make(zone="C", road_width_m=5.0, floor_area_m2=300), [])
    check(make(zone="C", road_width_m=5.0, floor_area_m2=301), ["A-5"])


def test_narrow_road_fractional_width_exact():
    # 7.5 m x 40% = 300%, which is exact. The cap of 200% for R2 is lower.
    check(make(zone="C", road_width_m=7.5, floor_area_m2=450), [])
    check(make(zone="C", road_width_m=7.5, floor_area_m2=451), ["A-5"])


def test_road_12m_not_narrow():
    check(make(zone="C", road_width_m=12.0, floor_area_m2=400), [])
    # 11.9 m x 60% = 714%, so only Art. 4 applies here
    check(make(zone="C", road_width_m=11.9, floor_area_m2=400), [])


def test_art4_and_art5_both():
    check(make(road_width_m=2.0, floor_area_m2=150), ["A-4", "A-5"])


# Article 6
def test_height():
    check(make(height_m=10.0), [])
    check(make(height_m=10.1), ["A-6"])
    check(make(zone="R2", height_m=20.0), [])
    check(make(zone="R2", height_m=20.5), ["A-6"])
    check(make(zone="C", height_m=150.0), [])


# Article 7
def test_setbacks_r1():
    check(make(setback_front_m=1.0, setback_side_m=1.0), [])
    check(make(setback_front_m=0.9), ["A-7"])
    check(make(setback_side_m=0.99), ["A-7"])
    check(make(setback_front_m=0.0, setback_side_m=0.0), ["A-7"])


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_setbacks_other_zones(zone):
    check(make(zone=zone, setback_front_m=0.0, setback_side_m=0.0), [])


# Article 8
def test_parking_apartment():
    base = dict(zone="R2", use="apartment")
    check(make(**base, dwelling_units=10, parking_spaces=0), [])
    check(make(**base, dwelling_units=11, parking_spaces=3), ["A-8"])
    check(make(**base, dwelling_units=11, parking_spaces=4), [])
    check(make(**base, dwelling_units=12, parking_spaces=4), [])
    check(make(**base, dwelling_units=13, parking_spaces=4), ["A-8"])
    check(make(**base, dwelling_units=13, parking_spaces=5), [])


def test_parking_non_apartment():
    check(make(zone="R2", use="office", dwelling_units=30, parking_spaces=0), [])


# Article 9
def test_multiple_violations_ordered():
    app = make(footprint_m2=90, floor_area_m2=300, height_m=15.0,
               road_width_m=2.0, setback_side_m=0.5, use="apartment",
               dwelling_units=20, parking_spaces=0)
    check(app, ["A-2", "A-4", "A-5", "A-6", "A-7", "A-8"])

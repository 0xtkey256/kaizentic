import pytest

import impl


def make(**over):
    app = {
        "zone": "R2",
        "lot_area_m2": 1000,
        "footprint_m2": 300,
        "floor_area_m2": 500,
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 3.0,
        "setback_side_m": 3.0,
        "use": "office",
        "dwelling_units": 0,
        "parking_spaces": 0,
    }
    app.update(over)
    return app


def check(app, expected):
    res = impl.review(app)
    assert sorted(res["violations"]) == sorted(expected)
    assert res["approved"] is (len(expected) == 0)


@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_safe_application_approved(zone):
    check(make(zone=zone), [])


def test_return_shape():
    res = impl.review(make())
    assert set(res) == {"approved", "violations"}
    assert isinstance(res["approved"], bool)
    assert isinstance(res["violations"], list)


# Article 2: coverage
@pytest.mark.parametrize("zone,limit", [("R1", 500), ("R2", 600), ("C", 800)])
def test_a2_coverage_boundary(zone, limit):
    check(make(zone=zone, footprint_m2=limit), [])
    check(make(zone=zone, footprint_m2=limit + 1), ["A-2"])


def test_a2_uses_ratio_not_absolute():
    check(make(zone="R1", lot_area_m2=200, footprint_m2=100, floor_area_m2=100), [])
    check(make(zone="R1", lot_area_m2=200, footprint_m2=101, floor_area_m2=101), ["A-2"])


# Article 3: corner lot bonus (+10 percentage points)
@pytest.mark.parametrize("zone,limit", [("R1", 600), ("R2", 700), ("C", 900)])
def test_a3_corner_bonus(zone, limit):
    fa = 1000 if zone != "R1" else 1000
    check(make(zone=zone, corner_lot=True, footprint_m2=limit, floor_area_m2=fa), [])
    check(make(zone=zone, corner_lot=True, footprint_m2=limit + 1, floor_area_m2=fa), ["A-2"])
    check(make(zone=zone, corner_lot=False, footprint_m2=limit, floor_area_m2=fa), ["A-2"])


# Article 4: floor area ratio
@pytest.mark.parametrize("zone,limit", [("R1", 1000), ("R2", 2000), ("C", 4000)])
def test_a4_far_boundary(zone, limit):
    check(make(zone=zone, floor_area_m2=limit), [])
    check(make(zone=zone, floor_area_m2=limit + 1), ["A-4"])


# Article 5: narrow road
def test_a5_residential_factor():
    check(make(zone="R2", road_width_m=4.0, floor_area_m2=1600), [])
    check(make(zone="R2", road_width_m=4.0, floor_area_m2=1601), ["A-5"])
    check(make(zone="R1", road_width_m=2.0, floor_area_m2=800), [])
    check(make(zone="R1", road_width_m=2.0, floor_area_m2=801), ["A-5"])


def test_a5_commercial_factor():
    check(make(zone="C", road_width_m=6.0, floor_area_m2=3600), [])
    check(make(zone="C", road_width_m=6.0, floor_area_m2=3601), ["A-5"])


def test_a5_and_a4_both():
    check(make(zone="R2", road_width_m=4.0, floor_area_m2=2001), ["A-4", "A-5"])


def test_a5_not_applied_at_12m_or_wider():
    check(make(zone="R2", road_width_m=12.0, floor_area_m2=2000), [])
    check(make(zone="C", road_width_m=30.0, floor_area_m2=4000), [])


def test_a5_decimal_width_exact():
    check(make(zone="R1", road_width_m=2.4, floor_area_m2=960), [])
    check(make(zone="R1", road_width_m=2.4, floor_area_m2=961), ["A-5"])
    check(make(zone="R1", road_width_m=2.5, floor_area_m2=1000), [])


# Article 6: height
def test_a6_height():
    check(make(zone="R1", height_m=10.0), [])
    check(make(zone="R1", height_m=10.01), ["A-6"])
    check(make(zone="R2", height_m=20.0), [])
    check(make(zone="R2", height_m=20.5), ["A-6"])
    check(make(zone="C", height_m=150.0), [])


# Article 7: R1 setbacks
def test_a7_setbacks():
    check(make(zone="R1", setback_front_m=1.0, setback_side_m=1.0), [])
    check(make(zone="R1", setback_front_m=0.99), ["A-7"])
    check(make(zone="R1", setback_side_m=0.5), ["A-7"])
    check(make(zone="R1", setback_front_m=0.0, setback_side_m=0.0), ["A-7"])
    check(make(zone="R2", setback_front_m=0.0, setback_side_m=0.0), [])
    check(make(zone="C", setback_front_m=0.0, setback_side_m=0.0), [])


# Article 8: parking
def test_a8_parking():
    apt = dict(use="apartment")
    check(make(dwelling_units=10, parking_spaces=0, **apt), [])
    check(make(dwelling_units=11, parking_spaces=4, **apt), [])
    check(make(dwelling_units=11, parking_spaces=3, **apt), ["A-8"])
    check(make(dwelling_units=12, parking_spaces=4, **apt), [])
    check(make(dwelling_units=12, parking_spaces=3, **apt), ["A-8"])
    check(make(dwelling_units=30, parking_spaces=10, **apt), [])
    check(make(dwelling_units=30, parking_spaces=9, **apt), ["A-8"])


def test_a8_only_apartments():
    check(make(use="house", dwelling_units=20, parking_spaces=0), [])
    check(make(use="office", dwelling_units=20, parking_spaces=0), [])


# Article 9: approval iff no violations
def test_a9_multiple_violations():
    app = make(zone="R1", footprint_m2=600, floor_area_m2=1100, height_m=12.0,
               setback_front_m=0.5, use="apartment", dwelling_units=12,
               parking_spaces=0, road_width_m=20.0)
    check(app, ["A-2", "A-4", "A-6", "A-7", "A-8"])

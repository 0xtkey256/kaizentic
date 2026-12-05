import pytest

import impl


def base(**overrides):
    """A permit that is far inside every limit; each test changes only what it needs."""
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 100,
        "floor_area_m2": 100,
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 3.0,
        "setback_side_m": 3.0,
        "use": "house",
        "dwelling_units": 0,
        "parking_spaces": 0,
    }
    app.update(overrides)
    return app


def violations(app):
    return impl.review(app)["violations"]


# Article 9 / general behaviour

def test_safe_application_is_approved():
    result = impl.review(base())
    assert result == {"approved": True, "violations": []}


def test_any_violation_means_not_approved():
    result = impl.review(base(height_m=11.0))
    assert result["approved"] is False
    assert result["violations"] == ["A-6"]


def test_multiple_violations_are_all_reported_in_article_order():
    app = base(
        zone="R1",
        footprint_m2=900,         # A-2 (90% > 50%)
        floor_area_m2=3000,       # A-4 (300% > 100%)
        height_m=15.0,            # A-6
        setback_front_m=0.5,      # A-7
        use="apartment",
        dwelling_units=11,        # A-8 (needs 4 spaces, has 0)
        parking_spaces=0,
    )
    result = impl.review(app)
    assert result["approved"] is False
    assert result["violations"] == ["A-2", "A-4", "A-6", "A-7", "A-8"]


# Article 2: coverage

@pytest.mark.parametrize("zone, ok_footprint, bad_footprint", [
    ("R1", 500, 501),
    ("R2", 600, 601),
    ("C", 800, 801),
])
def test_article2_coverage_boundary(zone, ok_footprint, bad_footprint):
    assert violations(base(zone=zone, footprint_m2=ok_footprint,
                           floor_area_m2=ok_footprint)) == []
    assert violations(base(zone=zone, footprint_m2=bad_footprint,
                           floor_area_m2=bad_footprint)) == ["A-2"]


# Article 3: corner lot adds 10 percentage points to coverage

@pytest.mark.parametrize("zone, ok_footprint, bad_footprint", [
    ("R1", 600, 601),   # 50% -> 60%
    ("R2", 700, 701),   # 60% -> 70%
    ("C", 900, 901),    # 80% -> 90%
])
def test_article3_corner_lot_raises_coverage_limit(zone, ok_footprint, bad_footprint):
    assert violations(base(zone=zone, corner_lot=True,
                           footprint_m2=ok_footprint,
                           floor_area_m2=ok_footprint)) == []
    assert violations(base(zone=zone, corner_lot=True,
                           footprint_m2=bad_footprint,
                           floor_area_m2=bad_footprint)) == ["A-2"]


def test_article3_non_corner_lot_does_not_get_the_bonus():
    assert violations(base(corner_lot=False, footprint_m2=600,
                           floor_area_m2=600)) == ["A-2"]


def test_article3_corner_bonus_does_not_loosen_far():
    # Corner lot: coverage fine, but FAR 150% still exceeds R1's 100%.
    assert violations(base(corner_lot=True, footprint_m2=100,
                           floor_area_m2=1500)) == ["A-4"]


# Article 4: floor area ratio

@pytest.mark.parametrize("zone, ok_floor, bad_floor", [
    ("R1", 1000, 1001),
    ("R2", 2000, 2001),
    ("C", 4000, 4001),
])
def test_article4_far_boundary(zone, ok_floor, bad_floor):
    assert violations(base(zone=zone, footprint_m2=100,
                           floor_area_m2=ok_floor)) == []
    assert violations(base(zone=zone, footprint_m2=100,
                           floor_area_m2=bad_floor)) == ["A-4"]


# Article 5: narrow road limits FAR to road width x 40% (R1, R2) or x 60% (C)

def test_article5_narrow_road_limits_far_in_commercial_zone():
    # Road 4 m -> limit 2.4. Zone limit 4.0 is not the binding one.
    assert violations(base(zone="C", road_width_m=4.0,
                           footprint_m2=100, floor_area_m2=2400)) == []
    assert violations(base(zone="C", road_width_m=4.0,
                           footprint_m2=100, floor_area_m2=3000)) == ["A-5"]


def test_article5_narrow_road_limits_far_in_r1():
    # Road 2 m -> limit 0.8. Zone limit 1.0 is not the binding one.
    assert violations(base(zone="R1", road_width_m=2.0,
                           footprint_m2=100, floor_area_m2=800)) == []
    assert violations(base(zone="R1", road_width_m=2.0,
                           footprint_m2=100, floor_area_m2=900)) == ["A-5"]


def test_article5_both_article4_and_article5_can_be_reported():
    # R1, road 2 m, FAR 1.1: exceeds zone limit 1.0 (A-4) and road limit 0.8 (A-5).
    assert violations(base(zone="R1", road_width_m=2.0,
                           footprint_m2=100, floor_area_m2=1100)) == ["A-4", "A-5"]


def test_article5_road_limit_is_not_stricter_than_zone_in_r2():
    # R2, road 8 m: road limit 3.2 is looser than zone limit 2.0, so only A-4 applies.
    assert violations(base(zone="R2", road_width_m=8.0,
                           footprint_m2=100, floor_area_m2=2500)) == ["A-4"]


def test_article5_does_not_apply_at_12_m():
    # Road exactly 12 m is not narrower than 12 m.
    assert violations(base(zone="R2", road_width_m=12.0,
                           footprint_m2=100, floor_area_m2=2000)) == []


# Article 6: height limits in R1 and R2

@pytest.mark.parametrize("zone, ok_height, bad_height", [
    ("R1", 10.0, 10.1),
    ("R2", 20.0, 20.1),
])
def test_article6_height_boundary(zone, ok_height, bad_height):
    assert violations(base(zone=zone, height_m=ok_height)) == []
    assert violations(base(zone=zone, height_m=bad_height)) == ["A-6"]


def test_article6_commercial_zone_has_no_height_limit():
    assert violations(base(zone="C", height_m=50.0)) == []


# Article 7: R1 setbacks at least 1.0 m

def test_article7_setbacks_exactly_1m_are_allowed():
    assert violations(base(zone="R1", setback_front_m=1.0,
                           setback_side_m=1.0)) == []


def test_article7_front_setback_too_small():
    assert violations(base(zone="R1", setback_front_m=0.9)) == ["A-7"]


def test_article7_side_setback_too_small():
    assert violations(base(zone="R1", setback_side_m=0.99)) == ["A-7"]


def test_article7_does_not_apply_to_r2():
    assert violations(base(zone="R2", setback_front_m=0.5,
                           setback_side_m=0.5)) == []


# Article 8: parking for apartments with more than 10 dwellings

def test_article8_ten_units_need_no_parking_rule():
    assert violations(base(use="apartment", dwelling_units=10,
                           parking_spaces=0)) == []


@pytest.mark.parametrize("units, required", [
    (11, 4),   # ceil(11 / 3) = 4
    (12, 4),   # 12 / 3 = 4 exactly
    (13, 5),   # ceil(13 / 3) = 5
    (30, 10),
])
def test_article8_required_parking_is_rounded_up(units, required):
    assert violations(base(use="apartment", dwelling_units=units,
                           parking_spaces=required)) == []
    assert violations(base(use="apartment", dwelling_units=units,
                           parking_spaces=required - 1)) == ["A-8"]


def test_article8_applies_only_to_apartments():
    assert violations(base(use="house", dwelling_units=11,
                           parking_spaces=0)) == []


# Article 2-8 combined: a corner R2 apartment that is fully compliant

def test_compliant_corner_apartment_is_approved():
    app = base(
        zone="R2",
        corner_lot=True,
        lot_area_m2=1000,
        footprint_m2=650,         # 65% <= 70% (60% + corner bonus)
        floor_area_m2=1800,       # 180% <= 200%
        height_m=18.0,
        road_width_m=15.0,
        setback_front_m=2.0,
        setback_side_m=2.0,
        use="apartment",
        dwelling_units=12,
        parking_spaces=4,         # ceil(12 / 3) = 4
    )
    result = impl.review(app)
    assert result == {"approved": True, "violations": []}

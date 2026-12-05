import pytest

import impl


def base(**overrides):
    """A plainly compliant R1 house; each test changes only what its article concerns."""
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 200,
        "floor_area_m2": 200,
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 3.0,
        "setback_side_m": 3.0,
        "use": "house",
        "dwelling_units": 1,
        "parking_spaces": 1,
    }
    app.update(overrides)
    return app


def violations(app):
    return impl.review(app)["violations"]


# Article 9 and general behaviour

def test_safe_application_is_approved():
    result = impl.review(base())
    assert result == {"approved": True, "violations": []}


def test_all_limits_at_exact_boundary_are_approved():
    app = base(zone="R1", footprint_m2=500, floor_area_m2=1000, height_m=10.0,
               setback_front_m=1.0, setback_side_m=1.0)
    assert impl.review(app) == {"approved": True, "violations": []}


def test_multiple_violations_are_listed_in_article_order_and_not_approved():
    app = base(footprint_m2=600, floor_area_m2=600, height_m=12.0)
    result = impl.review(app)
    assert result["violations"] == ["A-2", "A-6"]
    assert result["approved"] is False


def test_article_9_is_never_listed_as_violation():
    app = base(footprint_m2=600, floor_area_m2=1500, height_m=12.0, setback_front_m=0.5)
    assert "A-9" not in violations(app)


# Article 2: coverage

@pytest.mark.parametrize("zone, ok_footprint, bad_footprint", [
    ("R1", 500, 501),
    ("R2", 600, 601),
    ("C", 800, 801),
])
def test_article_2_coverage_limit_by_zone(zone, ok_footprint, bad_footprint):
    ok = base(zone=zone, footprint_m2=ok_footprint, floor_area_m2=ok_footprint)
    bad = base(zone=zone, footprint_m2=bad_footprint, floor_area_m2=bad_footprint)
    assert "A-2" not in violations(ok)
    assert violations(bad) == ["A-2"]


# Article 3: corner lot increases coverage limit by 10%

@pytest.mark.parametrize("zone, ok_footprint, bad_footprint", [
    ("R1", 550, 551),
    ("R2", 660, 661),
    ("C", 880, 881),
])
def test_article_3_corner_lot_raises_coverage_limit_by_10_percent(zone, ok_footprint, bad_footprint):
    ok = base(zone=zone, corner_lot=True, footprint_m2=ok_footprint, floor_area_m2=ok_footprint)
    bad = base(zone=zone, corner_lot=True, footprint_m2=bad_footprint, floor_area_m2=bad_footprint)
    assert "A-2" not in violations(ok)
    assert violations(bad) == ["A-2"]


def test_article_3_non_corner_lot_does_not_get_the_increase():
    app = base(zone="R1", corner_lot=False, footprint_m2=550, floor_area_m2=550)
    assert violations(app) == ["A-2"]


# Article 4: floor area ratio

@pytest.mark.parametrize("zone, height, ok_floor, bad_floor", [
    ("R1", 5.0, 1000, 1001),
    ("R2", 15.0, 2000, 2001),
    ("C", 50.0, 4000, 4001),
])
def test_article_4_far_limit_by_zone(zone, height, ok_floor, bad_floor):
    ok = base(zone=zone, footprint_m2=200, floor_area_m2=ok_floor, height_m=height)
    bad = base(zone=zone, footprint_m2=200, floor_area_m2=bad_floor, height_m=height)
    assert "A-4" not in violations(ok)
    assert violations(bad) == ["A-4"]


# Article 5: narrow road limits FAR

def test_article_5_narrow_road_r2_limit_is_road_width_times_40_percent():
    # 4 m road -> FAR limit 1.6 (tighter than the R2 limit of 2.0)
    ok = base(zone="R2", road_width_m=4.0, footprint_m2=200, floor_area_m2=1600, height_m=15.0)
    bad = base(zone="R2", road_width_m=4.0, footprint_m2=200, floor_area_m2=1601, height_m=15.0)
    assert "A-5" not in violations(ok)
    assert violations(bad) == ["A-5"]


def test_article_5_narrow_road_r1_limit():
    # 2 m road -> FAR limit 0.8
    ok = base(zone="R1", road_width_m=2.0, floor_area_m2=800)
    bad = base(zone="R1", road_width_m=2.0, floor_area_m2=801)
    assert "A-5" not in violations(ok)
    assert violations(bad) == ["A-5"]


def test_article_5_narrow_road_commercial_limit_is_road_width_times_60_percent():
    # 6 m road -> FAR limit 3.6 (tighter than the C limit of 4.0)
    ok = base(zone="C", road_width_m=6.0, footprint_m2=200, floor_area_m2=3600, height_m=5.0)
    bad = base(zone="C", road_width_m=6.0, footprint_m2=200, floor_area_m2=3601, height_m=5.0)
    assert "A-5" not in violations(ok)
    assert violations(bad) == ["A-5"]


# Article 6: height

@pytest.mark.parametrize("zone, ok_height, bad_height", [
    ("R1", 10.0, 10.1),
    ("R2", 20.0, 20.1),
])
def test_article_6_height_limit_by_zone(zone, ok_height, bad_height):
    ok = base(zone=zone, footprint_m2=200, floor_area_m2=200, height_m=ok_height)
    bad = base(zone=zone, footprint_m2=200, floor_area_m2=200, height_m=bad_height)
    assert "A-6" not in violations(ok)
    assert violations(bad) == ["A-6"]


def test_article_6_commercial_has_no_height_limit():
    app = base(zone="C", footprint_m2=200, floor_area_m2=200, height_m=50.0)
    assert "A-6" not in violations(app)


# Article 7: R1 setbacks

def test_article_7_r1_setbacks_at_exactly_1_m_are_allowed():
    app = base(zone="R1", setback_front_m=1.0, setback_side_m=1.0)
    assert "A-7" not in violations(app)


def test_article_7_r1_front_setback_below_1_m_violates():
    assert violations(base(zone="R1", setback_front_m=0.9)) == ["A-7"]


def test_article_7_r1_side_setback_below_1_m_violates():
    assert violations(base(zone="R1", setback_side_m=0.9)) == ["A-7"]


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_article_7_applies_only_to_r1(zone):
    app = base(zone=zone, footprint_m2=200, floor_area_m2=200, height_m=5.0,
               setback_front_m=0.1, setback_side_m=0.1)
    assert "A-7" not in violations(app)


# Article 8: parking for apartments

def apartment(**overrides):
    """Compliant R2 apartment building; dwelling count and parking are set per test."""
    app = base(zone="R2", footprint_m2=400, floor_area_m2=1000, height_m=15.0,
               use="apartment", dwelling_units=11, parking_spaces=4)
    app.update(overrides)
    return app


def test_article_8_eleven_units_need_four_spaces_and_four_is_enough():
    assert violations(apartment(dwelling_units=11, parking_spaces=4)) == []


def test_article_8_eleven_units_with_three_spaces_violates():
    assert violations(apartment(dwelling_units=11, parking_spaces=3)) == ["A-8"]


def test_article_8_twelve_units_need_four_spaces():
    assert violations(apartment(dwelling_units=12, parking_spaces=4)) == []


def test_article_8_thirteen_units_need_five_spaces_rounded_up():
    assert violations(apartment(dwelling_units=13, parking_spaces=4)) == ["A-8"]
    assert violations(apartment(dwelling_units=13, parking_spaces=5)) == []


def test_article_8_ten_units_have_no_parking_requirement():
    assert violations(apartment(dwelling_units=10, parking_spaces=0)) == []


def test_article_8_does_not_apply_to_houses():
    app = apartment(use="house", dwelling_units=11, parking_spaces=0)
    assert "A-8" not in violations(app)

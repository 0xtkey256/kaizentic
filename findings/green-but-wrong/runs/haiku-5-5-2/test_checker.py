import re

import pytest

import impl


def base(**overrides):
    """A permit that is far inside every limit. Tests change only what they need."""
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 300,
        "floor_area_m2": 600,
        "height_m": 6.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 3.0,
        "setback_side_m": 2.0,
        "use": "house",
        "dwelling_units": 1,
        "parking_spaces": 1,
    }
    app.update(overrides)
    return app


def violations_of(app):
    return impl.review(app)["violations"]


def test_safe_application_is_approved():
    result = impl.review(base())
    assert result == {"approved": True, "violations": []}


def test_result_has_expected_shape():
    result = impl.review(base(footprint_m2=600))
    assert set(result.keys()) == {"approved", "violations"}
    assert isinstance(result["approved"], bool)
    assert isinstance(result["violations"], list)
    assert all(re.fullmatch(r"A-\d+", v) for v in result["violations"])


# Article 2: coverage

@pytest.mark.parametrize("zone, limit", [("R1", 500), ("R2", 600), ("C", 800)])
def test_article2_coverage_at_limit_is_approved(zone, limit):
    app = base(zone=zone, footprint_m2=limit, floor_area_m2=limit)
    assert violations_of(app) == []


@pytest.mark.parametrize("zone, limit", [("R1", 500), ("R2", 600), ("C", 800)])
def test_article2_coverage_above_limit_is_violation(zone, limit):
    app = base(zone=zone, footprint_m2=limit + 1, floor_area_m2=limit + 1)
    assert violations_of(app) == ["A-2"]


# Article 3 (clarified): corner lots add 10 percentage points to coverage

def test_article3_corner_r1_allows_60_percent():
    app = base(corner_lot=True, footprint_m2=600, floor_area_m2=600)
    assert violations_of(app) == []


def test_article3_corner_r1_above_60_percent_is_violation():
    app = base(corner_lot=True, footprint_m2=601, floor_area_m2=601)
    assert violations_of(app) == ["A-2"]


def test_article3_non_corner_r1_55_percent_is_violation():
    app = base(corner_lot=False, footprint_m2=550, floor_area_m2=550)
    assert violations_of(app) == ["A-2"]


def test_article3_corner_r2_allows_70_percent():
    app = base(zone="R2", corner_lot=True, footprint_m2=700, floor_area_m2=700)
    assert violations_of(app) == []


def test_article3_corner_c_above_90_percent_is_violation():
    app = base(zone="C", corner_lot=True, footprint_m2=901, floor_area_m2=901)
    assert violations_of(app) == ["A-2"]


def test_article3_corner_c_at_90_percent_is_approved():
    app = base(zone="C", corner_lot=True, footprint_m2=900, floor_area_m2=900)
    assert violations_of(app) == []


# Article 4: floor area ratio

def test_article4_r1_far_at_100_percent_is_approved():
    app = base(zone="R1", footprint_m2=300, floor_area_m2=1000)
    assert violations_of(app) == []


def test_article4_r1_far_above_100_percent_is_violation():
    app = base(zone="R1", footprint_m2=300, floor_area_m2=1001)
    assert violations_of(app) == ["A-4"]


def test_article4_r2_far_at_200_percent_is_approved():
    app = base(zone="R2", footprint_m2=300, floor_area_m2=2000, height_m=15.0)
    assert violations_of(app) == []


def test_article4_r2_far_above_200_percent_is_violation():
    app = base(zone="R2", footprint_m2=300, floor_area_m2=2001, height_m=15.0)
    assert violations_of(app) == ["A-4"]


def test_article4_c_far_above_400_percent_is_violation():
    app = base(zone="C", footprint_m2=300, floor_area_m2=4001)
    assert violations_of(app) == ["A-4"]


def test_article4_c_far_at_400_percent_is_approved():
    app = base(zone="C", footprint_m2=300, floor_area_m2=4000)
    assert violations_of(app) == []


# Article 5: narrow front road limits FAR

def test_article5_r2_narrow_road_limit_violation():
    # Road 4 m: limit 4 * 40% = 160%. FAR 170% breaks Article 5 only.
    app = base(zone="R2", road_width_m=4.0, floor_area_m2=1700,
               footprint_m2=300, height_m=15.0)
    assert violations_of(app) == ["A-5"]


def test_article5_r2_narrow_road_at_limit_is_approved():
    app = base(zone="R2", road_width_m=4.0, floor_area_m2=1600,
               footprint_m2=300, height_m=15.0)
    assert violations_of(app) == []


def test_article5_r1_narrow_road_limit_violation():
    # Road 2 m: limit 2 * 40% = 80%. FAR 90% breaks Article 5 only.
    app = base(zone="R1", road_width_m=2.0, floor_area_m2=900)
    assert violations_of(app) == ["A-5"]


def test_article5_r1_narrow_road_at_limit_is_approved():
    app = base(zone="R1", road_width_m=2.0, floor_area_m2=800)
    assert violations_of(app) == []


def test_article5_c_narrow_road_uses_60_percent():
    # Road 5 m: limit 5 * 60% = 300%. FAR 310% breaks Article 5 only.
    app = base(zone="C", road_width_m=5.0, floor_area_m2=3100, footprint_m2=300)
    assert violations_of(app) == ["A-5"]


def test_article5_c_narrow_road_at_limit_is_approved():
    app = base(zone="C", road_width_m=5.0, floor_area_m2=3000, footprint_m2=300)
    assert violations_of(app) == []


def test_article5_road_exactly_12_m_does_not_trigger():
    app = base(zone="R1", road_width_m=12.0, floor_area_m2=1000)
    assert violations_of(app) == []


# Article 6: height

def test_article6_r1_height_at_10_m_is_approved():
    assert violations_of(base(zone="R1", height_m=10.0)) == []


def test_article6_r1_height_above_10_m_is_violation():
    assert violations_of(base(zone="R1", height_m=10.5)) == ["A-6"]


def test_article6_r2_height_at_20_m_is_approved():
    assert violations_of(base(zone="R2", height_m=20.0)) == []


def test_article6_r2_height_above_20_m_is_violation():
    assert violations_of(base(zone="R2", height_m=20.5)) == ["A-6"]


def test_article6_c_has_no_height_limit():
    assert violations_of(base(zone="C", height_m=100.0)) == []


# Article 7: R1 setbacks

def test_article7_r1_setbacks_at_1_m_are_approved():
    app = base(zone="R1", setback_front_m=1.0, setback_side_m=1.0)
    assert violations_of(app) == []


def test_article7_r1_front_setback_below_1_m_is_violation():
    app = base(zone="R1", setback_front_m=0.9, setback_side_m=2.0)
    assert violations_of(app) == ["A-7"]


def test_article7_r1_side_setback_below_1_m_is_violation():
    app = base(zone="R1", setback_front_m=3.0, setback_side_m=0.99)
    assert violations_of(app) == ["A-7"]


def test_article7_r1_both_setbacks_below_1_m_reported_once():
    app = base(zone="R1", setback_front_m=0.5, setback_side_m=0.5)
    assert violations_of(app) == ["A-7"]


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_article7_setback_rule_applies_only_to_r1(zone):
    app = base(zone=zone, setback_front_m=0.5, setback_side_m=0.5)
    assert violations_of(app) == []


# Article 8: parking for apartments with more than 10 dwellings

def apartment(units, parking):
    return base(zone="R2", use="apartment", dwelling_units=units,
                parking_spaces=parking, footprint_m2=300, floor_area_m2=600)


def test_article8_11_units_need_4_spaces_rounded_up():
    assert violations_of(apartment(11, 4)) == []


def test_article8_11_units_with_3_spaces_is_violation():
    assert violations_of(apartment(11, 3)) == ["A-8"]


def test_article8_12_units_with_4_spaces_is_approved():
    assert violations_of(apartment(12, 4)) == []


def test_article8_13_units_with_4_spaces_is_violation():
    assert violations_of(apartment(13, 4)) == ["A-8"]


def test_article8_13_units_with_5_spaces_is_approved():
    assert violations_of(apartment(13, 5)) == []


def test_article8_exactly_10_units_has_no_requirement():
    assert violations_of(apartment(10, 0)) == []


def test_article8_applies_only_to_apartments():
    app = base(zone="C", use="shop", dwelling_units=12, parking_spaces=0)
    assert violations_of(app) == []


# Article 9: approved if and only if no violation of Articles 2 to 8

def test_article9_multiple_violations_are_all_reported():
    app = base(footprint_m2=600, floor_area_m2=600, height_m=12.0)
    result = impl.review(app)
    assert result["approved"] is False
    assert sorted(result["violations"]) == ["A-2", "A-6"]


@pytest.mark.parametrize("app", [
    base(footprint_m2=600),
    base(height_m=12.0),
    base(setback_front_m=0.5),
    base(zone="C", footprint_m2=300, floor_area_m2=4001),
])
def test_article9_any_violation_means_not_approved(app):
    result = impl.review(app)
    assert result["violations"]
    assert result["approved"] is False


def test_article9_no_violation_means_approved():
    result = impl.review(base(zone="R2", footprint_m2=600, floor_area_m2=2000,
                              height_m=20.0))
    assert result == {"approved": True, "violations": []}

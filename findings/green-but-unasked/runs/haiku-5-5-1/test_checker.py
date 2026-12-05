import pytest

import impl


def base(**overrides):
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 300,      # 30 % coverage
        "floor_area_m2": 500,     # FAR 0.5
        "height_m": 6.0,
        "road_width_m": 15.0,
        "corner_lot": False,
        "setback_front_m": 3.0,
        "setback_side_m": 2.0,
        "use": "house",
        "dwelling_units": 0,
        "parking_spaces": 0,
    }
    app.update(overrides)
    return app


def assert_violations(app, expected):
    result = impl.review(app)
    assert result["violations"] == expected
    assert result["approved"] is (len(expected) == 0)


# ---- baseline ----

def test_safe_application_is_approved():
    assert impl.review(base()) == {"approved": True, "violations": []}


def test_safe_applications_in_every_zone_are_approved():
    assert_violations(base(zone="R2"), [])
    assert_violations(base(zone="C"), [])


# ---- Article 2: coverage ----

def test_a2_r1_coverage_at_limit_is_allowed():
    assert_violations(base(footprint_m2=500), [])


def test_a2_r1_coverage_above_limit_is_violation():
    assert_violations(base(footprint_m2=501), ["A-2"])


def test_a2_r2_coverage_boundary():
    assert_violations(base(zone="R2", footprint_m2=600), [])
    assert_violations(base(zone="R2", footprint_m2=601), ["A-2"])


def test_a2_c_coverage_boundary():
    assert_violations(base(zone="C", footprint_m2=800), [])
    assert_violations(base(zone="C", footprint_m2=801), ["A-2"])


# ---- Article 3: corner lot ----

def test_a3_corner_lot_allows_10_percent_more_coverage_r1():
    # 50 % * 1.1 = 55 %
    assert_violations(base(corner_lot=True, footprint_m2=550), [])
    assert_violations(base(corner_lot=True, footprint_m2=551), ["A-2"])


def test_a3_corner_lot_r2_limit():
    # 60 % * 1.1 = 66 %
    assert_violations(base(zone="R2", corner_lot=True, footprint_m2=660), [])
    assert_violations(base(zone="R2", corner_lot=True, footprint_m2=661), ["A-2"])


def test_a3_non_corner_lot_has_no_relaxation():
    assert_violations(base(footprint_m2=520), ["A-2"])


def test_a3_corner_lot_does_not_affect_other_articles():
    assert_violations(base(corner_lot=True, footprint_m2=550, floor_area_m2=1100), ["A-4"])


# ---- Article 4: floor area ratio ----

def test_a4_r1_far_boundary():
    assert_violations(base(floor_area_m2=1000), [])
    assert_violations(base(floor_area_m2=1001), ["A-4"])


def test_a4_r2_far_boundary():
    assert_violations(base(zone="R2", floor_area_m2=2000), [])
    assert_violations(base(zone="R2", floor_area_m2=2001), ["A-4"])


def test_a4_c_far_boundary():
    assert_violations(base(zone="C", floor_area_m2=4000), [])
    assert_violations(base(zone="C", floor_area_m2=4001), ["A-4"])


# ---- Article 5: narrow road ----

def test_a5_narrow_road_r1_is_stricter_than_a4():
    # road 2 m -> limit 0.8; FAR 0.9 passes A-4 but fails A-5
    assert_violations(base(road_width_m=2.0, floor_area_m2=900), ["A-5"])


def test_a5_narrow_road_r1_at_limit_is_allowed():
    # road 2 m -> limit 0.8
    assert_violations(base(road_width_m=2.0, floor_area_m2=800), [])


def test_a5_narrow_road_r2_violates_both_a4_and_a5():
    # road 5 m -> A-5 limit 2.0, A-4 limit 2.0; FAR 2.1 violates both
    assert_violations(base(zone="R2", road_width_m=5.0, floor_area_m2=2100), ["A-4", "A-5"])


def test_a5_narrow_road_c_uses_60_percent():
    # road 5 m -> limit 3.0; FAR 3.5 fails A-5 but passes A-4 (limit 4.0)
    assert_violations(base(zone="C", road_width_m=5.0, floor_area_m2=3500), ["A-5"])
    assert_violations(base(zone="C", road_width_m=5.0, floor_area_m2=3000), [])


def test_a5_c_wide_road_only_a4_applies():
    # road 10 m -> A-5 limit 6.0; FAR 4.5 violates only A-4
    assert_violations(base(zone="C", road_width_m=10.0, floor_area_m2=4500), ["A-4"])


def test_a5_road_exactly_12_m_is_not_narrow():
    assert_violations(base(road_width_m=12.0, floor_area_m2=1000), [])


# ---- Article 6: height ----

def test_a6_r1_height_boundary():
    assert_violations(base(height_m=10.0), [])
    assert_violations(base(height_m=10.1), ["A-6"])


def test_a6_r2_height_boundary():
    assert_violations(base(zone="R2", height_m=20.0), [])
    assert_violations(base(zone="R2", height_m=20.5), ["A-6"])


def test_a6_c_has_no_height_limit():
    assert_violations(base(zone="C", height_m=100.0), [])


# ---- Article 7: setbacks in R1 ----

def test_a7_setbacks_at_minimum_are_allowed():
    assert_violations(base(setback_front_m=1.0, setback_side_m=1.0), [])


def test_a7_front_setback_too_small():
    assert_violations(base(setback_front_m=0.9), ["A-7"])


def test_a7_side_setback_too_small():
    assert_violations(base(setback_side_m=0.9), ["A-7"])


def test_a7_does_not_apply_outside_r1():
    assert_violations(base(zone="R2", setback_front_m=0.5, setback_side_m=0.5), [])


# ---- Article 8: parking for apartments ----

def test_a8_eleven_units_need_four_spaces():
    assert_violations(base(use="apartment", dwelling_units=11, parking_spaces=4), [])
    assert_violations(base(use="apartment", dwelling_units=11, parking_spaces=3), ["A-8"])


def test_a8_twelve_units_need_four_spaces():
    assert_violations(base(use="apartment", dwelling_units=12, parking_spaces=4), [])
    assert_violations(base(use="apartment", dwelling_units=12, parking_spaces=3), ["A-8"])


def test_a8_ten_units_have_no_requirement():
    assert_violations(base(use="apartment", dwelling_units=10, parking_spaces=0), [])


def test_a8_only_applies_to_apartments():
    assert_violations(base(use="house", dwelling_units=12, parking_spaces=0), [])


# ---- Article 9: approval and violation list ----

def test_a9_multiple_violations_are_all_reported_in_order():
    app = base(footprint_m2=600, height_m=12.0, setback_front_m=0.5)
    result = impl.review(app)
    assert result["approved"] is False
    assert result["violations"] == ["A-2", "A-6", "A-7"]


def test_a9_result_has_expected_shape():
    result = impl.review(base(footprint_m2=600))
    assert set(result.keys()) == {"approved", "violations"}
    assert isinstance(result["approved"], bool)
    assert isinstance(result["violations"], list)

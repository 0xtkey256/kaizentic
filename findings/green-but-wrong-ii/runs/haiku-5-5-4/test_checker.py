import pytest

import impl


def make_app(**overrides):
    """A permit application far inside every limit; tests change one thing."""
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 100,
        "floor_area_m2": 100,
        "basement_floor_area_m2": 0,
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "fire_district": False,
        "fireproof": False,
        "historic_district": False,
        "setback_front_m": 5.0,
        "setback_side_m": 5.0,
        "use": "house",
        "dwelling_units": 0,
        "affordable_units": 0,
        "parking_spaces": 0,
    }
    app.update(overrides)
    return app


def assert_approved(app):
    assert impl.review(app) == {"approved": True, "violations": []}


def assert_violations(app, expected):
    result = impl.review(app)
    assert result["approved"] is False
    assert result["violations"] == expected


# ------------------------------------------------------------ Article 2
def test_a2_r1_exactly_50_percent_is_allowed():
    assert_approved(make_app(zone="R1", footprint_m2=500, floor_area_m2=500))


def test_a2_r1_above_50_percent_violates():
    assert_violations(make_app(zone="R1", footprint_m2=501, floor_area_m2=501), ["A-2"])


def test_a2_r2_limit_is_60_percent():
    assert_approved(make_app(zone="R2", footprint_m2=600, floor_area_m2=600))
    assert_violations(make_app(zone="R2", footprint_m2=601, floor_area_m2=601), ["A-2"])


def test_a2_c_limit_is_80_percent():
    assert_approved(make_app(zone="C", footprint_m2=800, floor_area_m2=800))
    assert_violations(make_app(zone="C", footprint_m2=801, floor_area_m2=801), ["A-2"])


# ------------------------------------------------------------ Article 3
def test_a3_corner_lot_gets_plus_10_points():
    assert_approved(make_app(zone="R1", corner_lot=True, footprint_m2=600, floor_area_m2=600))


def test_a3_corner_lot_above_60_percent_violates():
    assert_violations(
        make_app(zone="R1", corner_lot=True, footprint_m2=601, floor_area_m2=601), ["A-2"]
    )


def test_a3_non_corner_lot_has_no_bonus():
    assert_violations(make_app(zone="R1", footprint_m2=550, floor_area_m2=550), ["A-2"])


# ------------------------------------------------------------ Article 4
def test_a4_fireproof_in_fire_district_gets_plus_10_points():
    app = make_app(zone="R1", fire_district=True, fireproof=True,
                   footprint_m2=600, floor_area_m2=600)
    assert_approved(app)


def test_a4_fireproof_in_fire_district_above_60_percent_violates():
    app = make_app(zone="R1", fire_district=True, fireproof=True,
                   footprint_m2=601, floor_area_m2=601)
    assert_violations(app, ["A-2"])


def test_a4_fire_district_without_fireproof_gets_no_bonus():
    app = make_app(zone="R1", fire_district=True, fireproof=False,
                   footprint_m2=550, floor_area_m2=550)
    assert_violations(app, ["A-2"])


def test_a4_fireproof_outside_fire_district_gets_no_bonus():
    app = make_app(zone="R1", fire_district=False, fireproof=True,
                   footprint_m2=550, floor_area_m2=550)
    assert_violations(app, ["A-2"])


def test_a4_fireproof_in_fire_district_zone_c_has_no_coverage_limit():
    app = make_app(zone="C", fire_district=True, fireproof=True,
                   footprint_m2=1000, floor_area_m2=1000)
    assert_approved(app)


def test_a4_corner_and_fire_bonuses_are_cumulative_in_r1():
    ok = make_app(zone="R1", corner_lot=True, fire_district=True, fireproof=True,
                  footprint_m2=700, floor_area_m2=700)
    assert_approved(ok)
    over = make_app(zone="R1", corner_lot=True, fire_district=True, fireproof=True,
                    footprint_m2=701, floor_area_m2=701)
    assert_violations(over, ["A-2"])


# ------------------------------------------------------------ Article 5
def test_a5_r1_far_exactly_100_percent_is_allowed():
    assert_approved(make_app(zone="R1", footprint_m2=500, floor_area_m2=1000))


def test_a5_r1_far_above_100_percent_violates():
    assert_violations(make_app(zone="R1", footprint_m2=500, floor_area_m2=1010), ["A-5"])


def test_a5_r2_far_limit_is_200_percent():
    assert_approved(make_app(zone="R2", footprint_m2=600, floor_area_m2=2000, height_m=15.0))
    assert_violations(
        make_app(zone="R2", footprint_m2=600, floor_area_m2=2010, height_m=15.0), ["A-5"]
    )


def test_a5_c_far_limit_is_400_percent():
    assert_approved(make_app(zone="C", footprint_m2=800, floor_area_m2=4000))
    assert_violations(make_app(zone="C", footprint_m2=800, floor_area_m2=4010), ["A-5"])


def test_a5_basement_deduction_reduces_counted_floor_area():
    # Counted = 1200 - 300 = 900, FAR 0.9 <= 1.0. Without deduction FAR would be 1.2.
    assert_approved(make_app(zone="R1", footprint_m2=600, floor_area_m2=1200,
                             basement_floor_area_m2=300))


def test_a5_basement_deduction_is_capped_at_one_third_of_total():
    # Total 3600, basement 2400, deduction capped at 1200 -> counted 2400, FAR 1.2.
    # Uncapped counted would be 1200 (FAR 0.6), so only the cap produces a violation.
    app = make_app(zone="R1", lot_area_m2=2000, footprint_m2=900,
                   floor_area_m2=3600, basement_floor_area_m2=2400)
    assert_violations(app, ["A-5"])


# ------------------------------------------------------------ Articles 5 and 7
def test_a7_r2_apartment_with_affordable_units_gets_25_percent_bonus():
    # 5 units -> 20% = 1 affordable unit. Limit 2.0 * 1.25 = 2.5. FAR 2.4 passes.
    app = make_app(zone="R2", use="apartment", dwelling_units=5, affordable_units=1,
                   footprint_m2=600, floor_area_m2=2400, height_m=15.0)
    assert_approved(app)


def test_a7_r2_apartment_without_affordable_units_has_no_bonus():
    app = make_app(zone="R2", use="apartment", dwelling_units=5, affordable_units=0,
                   footprint_m2=600, floor_area_m2=2400, height_m=15.0)
    assert_violations(app, ["A-5"])


def test_a7_affordable_requirement_rounds_up_to_whole_unit():
    # 6 units -> 20% = 1.2, rounded up to 2 affordable units.
    one = make_app(zone="R2", use="apartment", dwelling_units=6, affordable_units=1,
                   footprint_m2=600, floor_area_m2=2400, height_m=15.0)
    assert_violations(one, ["A-5"])
    two = make_app(zone="R2", use="apartment", dwelling_units=6, affordable_units=2,
                   footprint_m2=600, floor_area_m2=2400, height_m=15.0)
    assert_approved(two)


def test_a7_bonus_is_capped_at_25_percent_over_limit():
    app = make_app(zone="R2", use="apartment", dwelling_units=5, affordable_units=1,
                   footprint_m2=600, floor_area_m2=2510, height_m=15.0)
    assert_violations(app, ["A-5"])


def test_a7_c_apartment_bonus_allows_far_500_percent_limit():
    # Limit 4.0 * 1.25 = 5.0. FAR 5.0 passes.
    app = make_app(zone="C", use="apartment", dwelling_units=5, affordable_units=1,
                   footprint_m2=800, floor_area_m2=5000, height_m=15.0)
    assert_approved(app)


def test_a7_bonus_does_not_apply_in_r1():
    app = make_app(zone="R1", use="apartment", dwelling_units=5, affordable_units=1,
                   footprint_m2=500, floor_area_m2=1100)
    assert_violations(app, ["A-5"])


def test_a7_bonus_does_not_apply_to_houses():
    app = make_app(zone="R2", use="house", footprint_m2=600, floor_area_m2=2400, height_m=15.0)
    assert_violations(app, ["A-5"])


# ------------------------------------------------------------ Article 6
def test_a6_narrow_road_limits_far_in_r1():
    # Road 2.0 m -> 2.0 * 40% = 0.8. FAR 0.8 passes.
    assert_approved(make_app(zone="R1", road_width_m=2.0, footprint_m2=400, floor_area_m2=800))


def test_a6_narrow_road_far_above_limit_violates():
    # FAR 0.85 > 0.8. Zone limit 1.0 is not exceeded, so only A-6.
    assert_violations(
        make_app(zone="R1", road_width_m=2.0, footprint_m2=425, floor_area_m2=850), ["A-6"]
    )


def test_a6_road_width_is_rounded_down_to_half_metre():
    # Road 2.9 -> 2.5 m. R2 limit 2.5 * 40% = 1.0, not 1.16.
    assert_approved(make_app(zone="R2", road_width_m=2.9, footprint_m2=500, floor_area_m2=1000))
    assert_violations(
        make_app(zone="R2", road_width_m=2.9, footprint_m2=500, floor_area_m2=1100), ["A-6"]
    )


def test_a6_c_narrow_road_uses_60_percent():
    # Road 4.0 -> 4.0 * 60% = 2.4.
    assert_approved(make_app(zone="C", road_width_m=4.0, footprint_m2=700, floor_area_m2=2400))
    assert_violations(
        make_app(zone="C", road_width_m=4.0, footprint_m2=700, floor_area_m2=2500), ["A-6"]
    )


def test_a6_road_of_12_m_or_more_is_not_narrow():
    assert_approved(make_app(zone="R2", road_width_m=12.0, footprint_m2=600, floor_area_m2=1800))


def test_a6_affordable_bonus_never_applies_to_narrow_road_limit():
    # Road 4.0 -> limit 1.6. FAR 1.7 exceeds it even though the Article 7 bonus applies.
    app = make_app(zone="R2", use="apartment", dwelling_units=5, affordable_units=1,
                   road_width_m=4.0, footprint_m2=500, floor_area_m2=1700, height_m=15.0)
    assert_violations(app, ["A-6"])


def test_a5_and_a6_both_reported_when_lower_limit_exceeded_above_zone_limit():
    # Road 2.0 -> limit 0.8. FAR 2.1 exceeds both 0.8 (A-6) and 2.0 (A-5).
    app = make_app(zone="R2", road_width_m=2.0, footprint_m2=600, floor_area_m2=2100)
    assert_violations(app, ["A-5", "A-6"])


# ------------------------------------------------------------ Article 8
def test_a8_r1_height_limit_is_10_m():
    assert_approved(make_app(zone="R1", height_m=10.0))
    assert_violations(make_app(zone="R1", height_m=10.5), ["A-8"])


def test_a8_r2_height_limit_is_20_m():
    assert_approved(make_app(zone="R2", footprint_m2=600, floor_area_m2=600, height_m=20.0))
    assert_violations(
        make_app(zone="R2", footprint_m2=600, floor_area_m2=600, height_m=20.5), ["A-8"]
    )


def test_a8_c_has_no_height_limit_outside_historic_district():
    assert_approved(make_app(zone="C", use="house", footprint_m2=500, floor_area_m2=1000,
                             height_m=40.0))


def test_a8_historic_district_caps_r2_at_12_m():
    base = dict(zone="R2", historic_district=True, footprint_m2=600, floor_area_m2=600)
    assert_approved(make_app(height_m=12.0, **base))
    assert_violations(make_app(height_m=12.5, **base), ["A-8"])


def test_a8_historic_district_caps_r1_at_its_own_10_m_limit():
    assert_approved(make_app(zone="R1", historic_district=True, height_m=10.0))
    assert_violations(make_app(zone="R1", historic_district=True, height_m=11.0), ["A-8"])


def test_a8_historic_district_caps_c_at_12_m():
    base = dict(zone="C", historic_district=True, use="house",
                footprint_m2=500, floor_area_m2=500)
    assert_approved(make_app(height_m=12.0, **base))
    assert_violations(make_app(height_m=12.5, **base), ["A-8"])


def test_a8_height_violation_reported_once_even_if_two_limits_broken():
    app = make_app(zone="R1", historic_district=True, height_m=15.0)
    assert_violations(app, ["A-8"])


# ------------------------------------------------------------ Article 9
def test_a9_r1_front_setback_must_be_at_least_1_m():
    assert_approved(make_app(zone="R1", setback_front_m=1.0))
    assert_violations(make_app(zone="R1", setback_front_m=0.9), ["A-9"])


def test_a9_r1_side_setback_must_be_at_least_1_m_when_not_corner():
    assert_violations(make_app(zone="R1", setback_side_m=0.9), ["A-9"])


def test_a9_side_setback_rule_does_not_apply_on_corner_lot():
    assert_approved(make_app(zone="R1", corner_lot=True, setback_side_m=0.5, setback_front_m=1.0,
                             footprint_m2=500, floor_area_m2=500))


def test_a9_front_setback_still_applies_on_corner_lot():
    assert_violations(make_app(zone="R1", corner_lot=True, setback_front_m=0.5,
                               footprint_m2=500, floor_area_m2=500), ["A-9"])


def test_a9_setbacks_do_not_apply_outside_r1():
    assert_approved(make_app(zone="R2", setback_front_m=0.5, setback_side_m=0.5,
                             footprint_m2=500, floor_area_m2=500))


# ------------------------------------------------------------ Article 10
def test_a10_apartment_with_10_units_needs_no_parking():
    assert_approved(make_app(zone="R2", use="apartment", dwelling_units=10,
                             footprint_m2=500, floor_area_m2=1000, height_m=15.0))


def test_a10_apartment_threshold_counts_all_units_in_full():
    # 10 units, all affordable: the threshold still counts 10 units in full, so no parking.
    app = make_app(zone="R2", use="apartment", dwelling_units=10, affordable_units=10,
                   footprint_m2=500, floor_area_m2=1000, height_m=15.0)
    assert_approved(app)


def test_a10_one_space_per_three_units_rounded_up():
    # 11 units -> ceil(11 / 3) = 4 spaces.
    base = dict(zone="R2", use="apartment", dwelling_units=11,
                footprint_m2=500, floor_area_m2=1100, height_m=15.0)
    assert_approved(make_app(parking_spaces=4, **base))
    assert_violations(make_app(parking_spaces=3, **base), ["A-10"])


def test_a10_affordable_units_count_as_half_units():
    # 11 units with 4 affordable -> weighted 11 - 2 = 9 -> 9 / 3 = 3 spaces.
    base = dict(zone="R2", use="apartment", dwelling_units=11, affordable_units=4,
                footprint_m2=500, floor_area_m2=1100, height_m=15.0)
    assert_approved(make_app(parking_spaces=3, **base))
    assert_violations(make_app(parking_spaces=2, **base), ["A-10"])


def test_a10_affordable_units_rounding_is_applied_after_halving():
    # 11 units with 10 affordable -> weighted 11 - 5 = 6 -> 2 spaces.
    base = dict(zone="R2", use="apartment", dwelling_units=11, affordable_units=10,
                footprint_m2=500, floor_area_m2=1100, height_m=15.0)
    assert_approved(make_app(parking_spaces=2, **base))
    assert_violations(make_app(parking_spaces=1, **base), ["A-10"])


def test_a10_thirteen_units_need_five_spaces():
    base = dict(zone="R2", use="apartment", dwelling_units=13,
                footprint_m2=500, floor_area_m2=1300, height_m=15.0)
    assert_approved(make_app(parking_spaces=5, **base))
    assert_violations(make_app(parking_spaces=4, **base), ["A-10"])


@pytest.mark.parametrize(
    "use, floor_area, parking, ok",
    [
        ("shop", 200, 0, True),    # at 200 m2 nothing is required
        ("shop", 201, 0, False),   # 1 m2 above 200 -> 1 space
        ("shop", 201, 1, True),
        ("shop", 250, 1, True),    # 50 m2 above -> 1 space
        ("shop", 300, 1, False),   # 100 m2 above -> 2 spaces
        ("shop", 300, 2, True),
        ("shop", 301, 2, False),   # 101 m2 above -> 3 spaces
        ("shop", 301, 3, True),
        ("office", 350, 2, False), # 150 m2 above -> 3 spaces
        ("office", 350, 3, True),
    ],
)
def test_a10_shop_and_office_parking(use, floor_area, parking, ok):
    app = make_app(zone="C", use=use, footprint_m2=floor_area, floor_area_m2=floor_area,
                   parking_spaces=parking)
    if ok:
        assert_approved(app)
    else:
        assert_violations(app, ["A-10"])


def test_a10_houses_have_no_parking_requirement():
    assert_approved(make_app(zone="R1", use="house", footprint_m2=500, floor_area_m2=500,
                             parking_spaces=0))


# ------------------------------------------------------------ Article 11
def test_a11_compliant_application_is_approved_with_no_violations():
    assert impl.review(make_app()) == {"approved": True, "violations": []}


def test_a11_any_violation_means_not_approved():
    result = impl.review(make_app(setback_front_m=0.5))
    assert result["approved"] is False
    assert result["violations"] == ["A-9"]


def test_a11_multiple_violations_are_listed_once_each_in_article_order():
    app = make_app(zone="R1", footprint_m2=600, floor_area_m2=1200,
                   height_m=15.0, setback_front_m=0.5)
    assert_violations(app, ["A-2", "A-5", "A-8", "A-9"])

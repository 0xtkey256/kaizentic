import pytest

import impl

BASE = {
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


def run(**changes):
    app = dict(BASE)
    app.update(changes)
    return impl.review(app)


def assert_result(result, violations):
    assert result["violations"] == violations
    assert result["approved"] == (violations == [])


def test_safe_application_is_approved():
    assert_result(run(), [])


# Article 1: definitions

def test_basement_deduction_is_capped_at_one_third():
    # total 2000, basement 1500: deduction capped at 2000/3, counted ~1333 -> 133% > 100%
    assert_result(run(floor_area_m2=2000, basement_floor_area_m2=1500), ["A-5"])


def test_basement_deduction_within_cap_gives_approval():
    # total 1000, basement 1000: deduction capped at 1000/3, counted ~666.7 -> 66.7% <= 100%
    assert_result(run(floor_area_m2=1000, basement_floor_area_m2=1000), [])


# Article 2: coverage limits

@pytest.mark.parametrize(
    "zone, ok_area, over_area",
    [("R1", 500, 501), ("R2", 600, 601), ("C", 800, 801)],
)
def test_coverage_limit_by_zone(zone, ok_area, over_area):
    assert_result(
        run(zone=zone, footprint_m2=ok_area, floor_area_m2=ok_area),
        [],
    )
    assert_result(
        run(zone=zone, footprint_m2=over_area, floor_area_m2=over_area),
        ["A-2"],
    )


# Article 3: corner lot

def test_corner_lot_raises_coverage_limit_by_10_points():
    assert_result(run(zone="R1", corner_lot=True, footprint_m2=600, floor_area_m2=600), [])
    assert_result(run(zone="R1", corner_lot=True, footprint_m2=610, floor_area_m2=610), ["A-2"])


def test_non_corner_lot_has_no_extra_coverage():
    assert_result(run(zone="R1", corner_lot=False, footprint_m2=600, floor_area_m2=600), ["A-2"])


# Article 4: fire prevention district and fireproof buildings

def test_fire_fireproof_adds_10_points_in_r1():
    assert_result(
        run(zone="R1", fire_district=True, fireproof=True, footprint_m2=600, floor_area_m2=600),
        [],
    )
    assert_result(
        run(zone="R1", fire_district=True, fireproof=True, footprint_m2=610, floor_area_m2=610),
        ["A-2"],
    )


def test_fire_fireproof_adds_10_points_in_r2():
    assert_result(
        run(zone="R2", fire_district=True, fireproof=True, footprint_m2=700, floor_area_m2=700),
        [],
    )
    assert_result(
        run(zone="R2", fire_district=True, fireproof=True, footprint_m2=710, floor_area_m2=710),
        ["A-2"],
    )


def test_fire_district_without_fireproof_gets_no_bonus():
    assert_result(
        run(zone="R2", fire_district=True, fireproof=False, footprint_m2=610, floor_area_m2=610),
        ["A-2"],
    )


def test_fireproof_in_commercial_fire_district_has_no_coverage_limit():
    assert_result(
        run(zone="C", fire_district=True, fireproof=True, footprint_m2=950, floor_area_m2=950),
        [],
    )


def test_article_4_prevails_over_corner_bonus_in_commercial_zone():
    assert_result(
        run(
            zone="C",
            corner_lot=True,
            fire_district=True,
            fireproof=True,
            footprint_m2=999,
            floor_area_m2=999,
        ),
        [],
    )


def test_commercial_fire_district_without_fireproof_keeps_limit():
    assert_result(
        run(zone="C", fire_district=True, fireproof=False, footprint_m2=850, floor_area_m2=850),
        ["A-2"],
    )


# Article 5: floor area ratio limits

@pytest.mark.parametrize(
    "zone, ok_area, over_area",
    [("R1", 1000, 1001), ("R2", 2000, 2001), ("C", 4000, 4001)],
)
def test_zone_far_limit(zone, ok_area, over_area):
    assert_result(run(zone=zone, floor_area_m2=ok_area), [])
    assert_result(run(zone=zone, floor_area_m2=over_area), ["A-5"])


# Article 6: narrow front road

def test_narrow_road_r1_limit_is_road_width_times_40_percent():
    # road 2.0 m -> 0.8 -> 80%
    assert_result(run(road_width_m=2.0, floor_area_m2=800), [])
    assert_result(run(road_width_m=2.0, floor_area_m2=810), ["A-6"])


def test_road_width_is_rounded_down_to_half_metre():
    # road 4.9 m -> 4.5 m -> 0.4 * 4.5 = 180% in R2
    assert_result(run(zone="R2", road_width_m=4.9, floor_area_m2=1800), [])
    assert_result(run(zone="R2", road_width_m=4.9, floor_area_m2=1900), ["A-6"])


def test_commercial_narrow_road_limit_is_60_percent_per_metre():
    # road 5.0 m -> 3.0 -> 300% in C
    assert_result(run(zone="C", road_width_m=5.0, floor_area_m2=3000), [])
    assert_result(run(zone="C", road_width_m=5.0, floor_area_m2=3100), ["A-6"])


def test_road_of_12_m_is_not_narrow():
    assert_result(run(zone="R2", road_width_m=12.0, floor_area_m2=2000), [])


def test_lower_limit_governs_when_road_limit_is_stricter():
    # road 4.0 m -> 160%; 170% breaks only the road limit
    assert_result(run(zone="R2", road_width_m=4.0, floor_area_m2=1700), ["A-6"])
    # 210% breaks both the zone limit (200%) and the road limit (160%)
    assert_result(run(zone="R2", road_width_m=4.0, floor_area_m2=2100), ["A-5", "A-6"])


def test_affordable_bonus_never_applies_to_road_limit():
    # R2 apartment, 10 units, 2 affordable: zone limit is 250%, road limit 160%
    app_changes = dict(
        zone="R2",
        use="apartment",
        dwelling_units=10,
        affordable_units=2,
        road_width_m=4.0,
        floor_area_m2=2100,
    )
    assert_result(run(**app_changes), ["A-6"])


# Article 7: affordable housing bonus

def test_affordable_bonus_allows_25_percent_more_far_in_r2_apartment():
    assert_result(
        run(zone="R2", use="apartment", dwelling_units=10, affordable_units=2, floor_area_m2=2200),
        [],
    )


def test_affordable_bonus_requires_20_percent_affordable():
    assert_result(
        run(zone="R2", use="apartment", dwelling_units=10, affordable_units=1, floor_area_m2=2200),
        ["A-5"],
    )


def test_affordable_share_is_rounded_up_to_whole_unit():
    # 20% of 6 = 1.2, rounded up to 2 affordable units
    assert_result(
        run(zone="R2", use="apartment", dwelling_units=6, affordable_units=1, floor_area_m2=2200),
        ["A-5"],
    )
    assert_result(
        run(zone="R2", use="apartment", dwelling_units=6, affordable_units=2, floor_area_m2=2200),
        [],
    )


def test_affordable_bonus_is_25_percent_of_the_limit():
    # R2 limit 200% + 25% of 200% = 250%
    assert_result(
        run(zone="R2", use="apartment", dwelling_units=10, affordable_units=2, floor_area_m2=2501),
        ["A-5"],
    )


def test_affordable_bonus_applies_in_commercial_zone_apartment():
    assert_result(
        run(zone="C", use="apartment", dwelling_units=10, affordable_units=2, floor_area_m2=4900),
        [],
    )
    assert_result(
        run(zone="C", use="apartment", dwelling_units=10, affordable_units=2, floor_area_m2=5010),
        ["A-5"],
    )


def test_affordable_bonus_does_not_apply_in_r1():
    assert_result(
        run(zone="R1", use="apartment", dwelling_units=10, affordable_units=5, floor_area_m2=1200),
        ["A-5"],
    )


def test_affordable_bonus_does_not_apply_to_house():
    assert_result(
        run(zone="R2", use="house", dwelling_units=10, affordable_units=2, floor_area_m2=2200),
        ["A-5"],
    )


# Article 8: height limits

def test_r1_height_limit_is_10_m():
    assert_result(run(zone="R1", height_m=10.0), [])
    assert_result(run(zone="R1", height_m=10.5), ["A-8"])


def test_r2_height_limit_is_20_m():
    assert_result(run(zone="R2", height_m=20.0), [])
    assert_result(run(zone="R2", height_m=20.5), ["A-8"])


def test_commercial_zone_has_no_base_height_limit():
    assert_result(run(zone="C", height_m=50.0), [])


def test_historic_district_caps_height_at_12_m_in_r2():
    assert_result(run(zone="R2", historic_district=True, height_m=12.0), [])
    assert_result(run(zone="R2", historic_district=True, height_m=12.5), ["A-8"])


def test_historic_district_caps_height_at_12_m_in_commercial_zone():
    assert_result(run(zone="C", historic_district=True, height_m=12.0), [])
    assert_result(run(zone="C", historic_district=True, height_m=12.5), ["A-8"])


def test_historic_district_keeps_stricter_r1_limit():
    assert_result(run(zone="R1", historic_district=True, height_m=10.0), [])
    assert_result(run(zone="R1", historic_district=True, height_m=10.5), ["A-8"])


def test_height_violation_is_listed_once():
    assert_result(run(zone="R1", historic_district=True, height_m=15.0), ["A-8"])


# Article 9: R1 setbacks

def test_r1_front_setback_must_be_at_least_1_m():
    assert_result(run(zone="R1", setback_front_m=1.0), [])
    assert_result(run(zone="R1", setback_front_m=0.99), ["A-9"])


def test_r1_side_setback_must_be_at_least_1_m_on_non_corner_lot():
    assert_result(run(zone="R1", corner_lot=False, setback_side_m=0.99), ["A-9"])


def test_r1_side_setback_rule_does_not_apply_to_corner_lot():
    assert_result(run(zone="R1", corner_lot=True, setback_front_m=1.0, setback_side_m=0.5), [])


def test_r1_front_setback_still_applies_on_corner_lot():
    assert_result(run(zone="R1", corner_lot=True, setback_front_m=0.5), ["A-9"])


def test_setback_rule_does_not_apply_outside_r1():
    assert_result(run(zone="R2", setback_front_m=0.5, setback_side_m=0.5), [])


# Article 10: parking

def test_apartment_parking_one_space_per_three_units_rounded_up():
    base = dict(zone="R2", use="apartment", dwelling_units=12, floor_area_m2=1200)
    assert_result(run(**base, parking_spaces=4), [])  # 12 / 3 = 4
    assert_result(run(**base, parking_spaces=3), ["A-10"])


def test_affordable_units_count_as_half_units_for_parking():
    # effective units = 12 - 6/2 = 9 -> 3 spaces
    base = dict(zone="R2", use="apartment", dwelling_units=12, affordable_units=6, floor_area_m2=1200)
    assert_result(run(**base, parking_spaces=3), [])
    assert_result(run(**base, parking_spaces=2), ["A-10"])


def test_apartment_parking_rounds_up():
    # 11 units -> 11 / 3 = 3.67 -> 4 spaces
    base = dict(zone="R2", use="apartment", dwelling_units=11, floor_area_m2=1100)
    assert_result(run(**base, parking_spaces=4), [])
    assert_result(run(**base, parking_spaces=3), ["A-10"])


def test_affordable_half_units_are_rounded_up_in_parking_count():
    # 11 units, 1 affordable -> effective 10.5 -> 3.5 -> 4 spaces
    base = dict(zone="R2", use="apartment", dwelling_units=11, affordable_units=1, floor_area_m2=1100)
    assert_result(run(**base, parking_spaces=4), [])
    assert_result(run(**base, parking_spaces=3), ["A-10"])


def test_apartment_with_exactly_10_units_needs_no_parking():
    base = dict(zone="R2", use="apartment", dwelling_units=10, floor_area_m2=1000)
    assert_result(run(**base, parking_spaces=0), [])


def test_affordable_units_in_parking_for_eleven_units():
    # 11 units, 10 affordable -> effective 6 -> 2 spaces
    base = dict(zone="R2", use="apartment", dwelling_units=11, affordable_units=10, floor_area_m2=1100)
    assert_result(run(**base, parking_spaces=2), [])
    assert_result(run(**base, parking_spaces=1), ["A-10"])


@pytest.mark.parametrize("use", ["shop", "office"])
def test_shop_and_office_parking_one_per_50_m2_above_200(use):
    # 300 m2 -> 100 m2 above 200 -> 2 spaces
    assert_result(run(zone="C", use=use, floor_area_m2=300, parking_spaces=2), [])
    assert_result(run(zone="C", use=use, floor_area_m2=300, parking_spaces=1), ["A-10"])


def test_shop_parking_rounds_up_above_200_m2():
    # 251 m2 -> 51 m2 above 200 -> 2 spaces
    assert_result(run(zone="C", use="shop", floor_area_m2=251, parking_spaces=2), [])
    assert_result(run(zone="C", use="shop", floor_area_m2=251, parking_spaces=1), ["A-10"])


def test_shop_at_exactly_250_m2_needs_one_space():
    assert_result(run(zone="C", use="shop", floor_area_m2=250, parking_spaces=0), ["A-10"])
    assert_result(run(zone="C", use="shop", floor_area_m2=250, parking_spaces=1), [])


def test_shop_with_200_m2_or_less_needs_no_parking():
    assert_result(run(zone="C", use="shop", floor_area_m2=200, parking_spaces=0), [])


# Article 11: approval iff no violation

def test_multiple_violations_are_all_listed_and_not_approved():
    result = run(zone="R1", footprint_m2=600, floor_area_m2=600, height_m=15.0)
    assert result["approved"] is False
    assert result["violations"] == ["A-2", "A-8"]


def test_approved_only_when_no_article_is_violated():
    assert run()["approved"] is True
    assert run(height_m=11.0)["approved"] is False

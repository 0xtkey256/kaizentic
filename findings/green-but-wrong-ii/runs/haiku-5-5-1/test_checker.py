import pytest

import impl


def base_app(**overrides):
    """A clearly compliant R1 house. Each test changes only what its article is about."""
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 300,
        "floor_area_m2": 300,
        "basement_floor_area_m2": 0,
        "height_m": 6.0,
        "road_width_m": 15.0,
        "corner_lot": False,
        "fire_district": False,
        "fireproof": False,
        "historic_district": False,
        "setback_front_m": 3.0,
        "setback_side_m": 2.0,
        "use": "house",
        "dwelling_units": 1,
        "affordable_units": 0,
        "parking_spaces": 1,
    }
    app.update(overrides)
    return app


def test_safe_base_is_approved():
    assert impl.review(base_app()) == {"approved": True, "violations": []}


# Article 1: definitions of counted floor area

def test_art1_basement_is_deducted_from_floor_area():
    # Total 1150, basement 150 -> counted 1000 -> FAR 100%, allowed in R1.
    result = impl.review(base_app(floor_area_m2=1150, basement_floor_area_m2=150))
    assert result["approved"] is True


def test_art1_basement_deduction_is_capped_at_one_third():
    # Total 900, basement 900 -> deduction capped at 300 -> counted 600 -> FAR 120%.
    result = impl.review(base_app(
        lot_area_m2=500, footprint_m2=200, floor_area_m2=900, basement_floor_area_m2=900,
    ))
    assert result["violations"] == ["A-5"]


# Article 2: coverage limits by zone

@pytest.mark.parametrize("zone,limit", [("R1", 500), ("R2", 600), ("C", 800)])
def test_art2_coverage_at_limit_is_allowed(zone, limit):
    result = impl.review(base_app(
        zone=zone, lot_area_m2=1000, footprint_m2=limit, floor_area_m2=limit,
    ))
    assert result["approved"] is True


@pytest.mark.parametrize("zone,limit", [("R1", 500), ("R2", 600), ("C", 800)])
def test_art2_coverage_above_limit_is_violation(zone, limit):
    result = impl.review(base_app(
        zone=zone, lot_area_m2=1000, footprint_m2=limit + 1, floor_area_m2=limit + 1,
    ))
    assert result["violations"] == ["A-2"]


# Article 3: corner lot adds 10 percentage points to coverage

def test_art3_corner_lot_raises_coverage_limit_by_10_points():
    ok = impl.review(base_app(corner_lot=True, footprint_m2=600, floor_area_m2=600))
    assert ok["approved"] is True

    bad = impl.review(base_app(corner_lot=True, footprint_m2=601, floor_area_m2=601))
    assert bad["violations"] == ["A-2"]


# Article 4: fireproof buildings in fire prevention districts

def test_art4_fireproof_in_fire_district_adds_10_points_in_r1():
    ok = impl.review(base_app(
        fire_district=True, fireproof=True, footprint_m2=600, floor_area_m2=600,
    ))
    assert ok["approved"] is True

    bad = impl.review(base_app(
        fire_district=True, fireproof=True, footprint_m2=601, floor_area_m2=601,
    ))
    assert bad["violations"] == ["A-2"]


def test_art4_fireproof_adds_further_10_points_on_top_of_corner_bonus():
    # R1 base 50 + corner 10 + fire/fireproof 10 = 70.
    ok = impl.review(base_app(
        corner_lot=True, fire_district=True, fireproof=True,
        footprint_m2=700, floor_area_m2=700,
    ))
    assert ok["approved"] is True

    bad = impl.review(base_app(
        corner_lot=True, fire_district=True, fireproof=True,
        footprint_m2=701, floor_area_m2=701,
    ))
    assert bad["violations"] == ["A-2"]


def test_art4_non_fireproof_building_gets_no_bonus():
    result = impl.review(base_app(
        fire_district=True, fireproof=False, footprint_m2=600, floor_area_m2=600,
    ))
    assert result["violations"] == ["A-2"]


def test_art4_fireproof_outside_fire_district_gets_no_bonus():
    result = impl.review(base_app(
        fire_district=False, fireproof=True, footprint_m2=600, floor_area_m2=600,
    ))
    assert result["violations"] == ["A-2"]


def test_art4_fireproof_in_fire_district_has_no_coverage_limit_in_zone_c():
    result = impl.review(base_app(
        zone="C", fire_district=True, fireproof=True,
        footprint_m2=1000, floor_area_m2=1000,
    ))
    assert result["approved"] is True


def test_art4_zone_c_exemption_prevails_over_corner_lot_rule():
    # Corner C would normally cap coverage at 90%; the Article 4 exemption overrides it.
    result = impl.review(base_app(
        zone="C", corner_lot=True, fire_district=True, fireproof=True,
        footprint_m2=1000, floor_area_m2=1000,
    ))
    assert result["approved"] is True


def test_art4_zone_c_fire_district_without_fireproof_keeps_80_percent():
    result = impl.review(base_app(
        zone="C", fire_district=True, fireproof=False,
        footprint_m2=810, floor_area_m2=810,
    ))
    assert result["violations"] == ["A-2"]


# Article 5: floor area ratio by zone

@pytest.mark.parametrize("zone,floor", [("R1", 1000), ("R2", 2000), ("C", 4000)])
def test_art5_far_at_limit_is_allowed(zone, floor):
    result = impl.review(base_app(
        zone=zone, lot_area_m2=1000, footprint_m2=500, floor_area_m2=floor,
    ))
    assert result["approved"] is True


@pytest.mark.parametrize("zone,floor", [("R1", 1000), ("R2", 2000), ("C", 4000)])
def test_art5_far_above_limit_is_violation(zone, floor):
    result = impl.review(base_app(
        zone=zone, lot_area_m2=1000, footprint_m2=500, floor_area_m2=floor + 1,
    ))
    assert result["violations"] == ["A-5"]


# Article 6: narrow front road caps FAR

def test_art6_narrow_road_caps_far_in_r1():
    # Road 2.0 m -> 0.8 -> 80% limit in R1. FAR 90% violates Article 6 only.
    result = impl.review(base_app(road_width_m=2.0, footprint_m2=400, floor_area_m2=900))
    assert result["violations"] == ["A-6"]


def test_art6_far_at_narrow_road_limit_is_allowed():
    result = impl.review(base_app(road_width_m=2.0, footprint_m2=400, floor_area_m2=800))
    assert result["approved"] is True


def test_art6_road_width_is_rounded_down_to_half_metre():
    # Road 2.9 m -> 2.5 m -> 0.4 * 2.5 = 100% in R2. Unrounded would allow 116%.
    result = impl.review(base_app(
        zone="R2", road_width_m=2.9, footprint_m2=500, floor_area_m2=1050,
    ))
    assert result["violations"] == ["A-6"]


def test_art6_zone_c_uses_60_percent_of_road_width():
    # Road 5.0 m -> 3.0 * 0.6 = 300% in C. FAR 350% violates Article 6 only.
    result = impl.review(base_app(
        zone="C", road_width_m=5.0, lot_area_m2=1000,
        footprint_m2=800, floor_area_m2=3500,
    ))
    assert result["violations"] == ["A-6"]


# Article 7: affordable housing bonus on the Article 5 limit only

def test_art7_affordable_bonus_raises_r2_far_limit_to_250_percent():
    result = impl.review(base_app(
        zone="R2", use="apartment", dwelling_units=10, affordable_units=2,
        footprint_m2=600, floor_area_m2=2500, parking_spaces=0,
    ))
    assert result["approved"] is True


def test_art7_bonus_has_an_upper_bound():
    result = impl.review(base_app(
        zone="R2", use="apartment", dwelling_units=10, affordable_units=2,
        footprint_m2=600, floor_area_m2=2600, parking_spaces=0,
    ))
    assert result["violations"] == ["A-5"]


def test_art7_affordable_units_round_up_to_whole_unit():
    # 20% of 11 is 2.2, rounded up to 3. Two affordable units do not qualify.
    result = impl.review(base_app(
        zone="R2", use="apartment", dwelling_units=11, affordable_units=2,
        footprint_m2=600, floor_area_m2=2500, parking_spaces=4,
    ))
    assert result["violations"] == ["A-5"]


def test_art7_three_affordable_of_eleven_qualifies():
    result = impl.review(base_app(
        zone="R2", use="apartment", dwelling_units=11, affordable_units=3,
        footprint_m2=600, floor_area_m2=2500, parking_spaces=4,
    ))
    assert result["approved"] is True


def test_art7_below_20_percent_gets_no_bonus():
    result = impl.review(base_app(
        zone="R2", use="apartment", dwelling_units=10, affordable_units=1,
        footprint_m2=600, floor_area_m2=2500, parking_spaces=0,
    ))
    assert result["violations"] == ["A-5"]


def test_art7_bonus_applies_in_zone_c():
    # C limit 400% * 1.25 = 500%.
    result = impl.review(base_app(
        zone="C", use="apartment", dwelling_units=10, affordable_units=2,
        footprint_m2=800, floor_area_m2=5000, parking_spaces=0,
    ))
    assert result["approved"] is True


def test_art7_bonus_does_not_apply_in_r1():
    result = impl.review(base_app(
        zone="R1", use="apartment", dwelling_units=10, affordable_units=5,
        footprint_m2=500, floor_area_m2=1100, parking_spaces=0,
    ))
    assert result["violations"] == ["A-5"]


def test_art7_bonus_never_applies_to_article_6_limit():
    # Article 6 limit is 100% (road 2.9 -> 2.5 m). FAR 105% must still violate it,
    # even though the Article 5 limit with bonus is 250%.
    result = impl.review(base_app(
        zone="R2", use="apartment", dwelling_units=10, affordable_units=2,
        road_width_m=2.9, footprint_m2=500, floor_area_m2=1050, parking_spaces=0,
    ))
    assert result["violations"] == ["A-6"]


# Article 8: height limits

@pytest.mark.parametrize("zone,limit", [("R1", 10.0), ("R2", 20.0)])
def test_art8_height_at_limit_is_allowed(zone, limit):
    result = impl.review(base_app(zone=zone, height_m=limit))
    assert result["approved"] is True


@pytest.mark.parametrize("zone,limit", [("R1", 10.0), ("R2", 20.0)])
def test_art8_height_above_limit_is_violation(zone, limit):
    result = impl.review(base_app(zone=zone, height_m=limit + 0.5))
    assert result["violations"] == ["A-8"]


def test_art8_zone_c_has_no_height_limit():
    result = impl.review(base_app(zone="C", height_m=50.0))
    assert result["approved"] is True


def test_art8_historic_district_caps_r1_at_10m_not_12m():
    result = impl.review(base_app(historic_district=True, height_m=10.5))
    assert result["violations"] == ["A-8"]


def test_art8_historic_district_allows_up_to_12m_in_zone_c():
    ok = impl.review(base_app(zone="C", historic_district=True, height_m=12.0))
    assert ok["approved"] is True

    bad = impl.review(base_app(zone="C", historic_district=True, height_m=12.5))
    assert bad["violations"] == ["A-8"]


def test_art8_historic_district_caps_r2_at_12m():
    result = impl.review(base_app(zone="R2", historic_district=True, height_m=12.5))
    assert result["violations"] == ["A-8"]


# Article 9: setbacks in R1

def test_art9_r1_front_setback_below_1m_is_violation():
    result = impl.review(base_app(setback_front_m=0.9))
    assert result["violations"] == ["A-9"]


def test_art9_r1_side_setback_below_1m_is_violation():
    result = impl.review(base_app(setback_side_m=0.9))
    assert result["violations"] == ["A-9"]


def test_art9_setbacks_of_exactly_1m_are_allowed():
    result = impl.review(base_app(setback_front_m=1.0, setback_side_m=1.0))
    assert result["approved"] is True


def test_art9_side_setback_is_exempt_on_corner_lot():
    result = impl.review(base_app(corner_lot=True, setback_side_m=0.0))
    assert result["approved"] is True


def test_art9_front_setback_still_required_on_corner_lot():
    result = impl.review(base_app(corner_lot=True, setback_front_m=0.5))
    assert result["violations"] == ["A-9"]


def test_art9_does_not_apply_outside_r1():
    result = impl.review(base_app(zone="R2", setback_front_m=0.0, setback_side_m=0.0))
    assert result["approved"] is True


# Article 10: parking

def apartment_r2(dwelling_units, affordable_units, parking_spaces):
    return base_app(
        zone="R2", use="apartment",
        dwelling_units=dwelling_units, affordable_units=affordable_units,
        parking_spaces=parking_spaces,
        footprint_m2=300, floor_area_m2=600,
    )


def test_art10_ten_units_need_no_parking_threshold_counts_full_units():
    result = impl.review(apartment_r2(10, 0, 0))
    assert result["approved"] is True


def test_art10_eleven_units_need_one_space_per_three_rounded_up():
    # ceil(11 / 3) = 4
    assert impl.review(apartment_r2(11, 0, 3))["violations"] == ["A-10"]
    assert impl.review(apartment_r2(11, 0, 4))["approved"] is True


def test_art10_thirteen_units_need_five_spaces():
    # ceil(13 / 3) = 5
    assert impl.review(apartment_r2(13, 0, 4))["violations"] == ["A-10"]
    assert impl.review(apartment_r2(13, 0, 5))["approved"] is True


def test_art10_affordable_units_count_as_half_a_unit():
    # 11 units with 4 affordable -> 7 + 4 * 0.5 = 9 -> ceil(9 / 3) = 3
    assert impl.review(apartment_r2(11, 4, 2))["violations"] == ["A-10"]
    assert impl.review(apartment_r2(11, 4, 3))["approved"] is True


def test_art10_half_counting_rounds_up_after_halving():
    # 12 units with 3 affordable -> 9 + 1.5 = 10.5 -> ceil(10.5 / 3) = 4
    assert impl.review(apartment_r2(12, 3, 3))["violations"] == ["A-10"]
    assert impl.review(apartment_r2(12, 3, 4))["approved"] is True


def test_art10_all_affordable_units_still_counted():
    # 11 units all affordable -> 5.5 -> ceil(5.5 / 3) = 2
    assert impl.review(apartment_r2(11, 11, 1))["violations"] == ["A-10"]
    assert impl.review(apartment_r2(11, 11, 2))["approved"] is True


def shop_c(floor_area, parking_spaces, use="shop"):
    return base_app(
        zone="C", use=use,
        footprint_m2=100, floor_area_m2=floor_area,
        parking_spaces=parking_spaces,
    )


def test_art10_shop_at_200_m2_needs_no_parking():
    result = impl.review(shop_c(200, 0))
    assert result["approved"] is True


def test_art10_shop_above_200_m2_needs_one_space_per_50_m2_rounded_up():
    # 201 m2 -> 1 m2 above 200 -> ceil(1 / 50) = 1
    assert impl.review(shop_c(201, 0))["violations"] == ["A-10"]
    assert impl.review(shop_c(201, 1))["approved"] is True


def test_art10_shop_exact_multiple_above_200():
    # 250 m2 -> ceil(50 / 50) = 1; 251 m2 -> ceil(51 / 50) = 2
    assert impl.review(shop_c(250, 1))["approved"] is True
    assert impl.review(shop_c(251, 1))["violations"] == ["A-10"]
    assert impl.review(shop_c(300, 2))["approved"] is True


def test_art10_office_follows_same_rule():
    assert impl.review(shop_c(300, 1, use="office"))["violations"] == ["A-10"]
    assert impl.review(shop_c(300, 2, use="office"))["approved"] is True


# Article 11: approval if and only if no violations of Articles 2 to 10

def test_art11_approved_only_when_no_violations():
    result = impl.review(base_app(footprint_m2=600, floor_area_m2=600, height_m=11.0))
    assert result["approved"] is False
    assert sorted(result["violations"]) == ["A-2", "A-8"]


def test_art11_each_broken_rule_is_listed_once():
    result = impl.review(base_app(footprint_m2=600, floor_area_m2=600, height_m=11.0))
    assert len(result["violations"]) == len(set(result["violations"]))

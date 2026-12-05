import impl


def make_app(**overrides):
    """A permit application far inside every limit; tests change only what they need."""
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 100,
        "floor_area_m2": 100,
        "basement_floor_area_m2": 0,
        "height_m": 5.0,
        "road_width_m": 15.0,
        "corner_lot": False,
        "fire_district": False,
        "fireproof": False,
        "historic_district": False,
        "setback_front_m": 5.0,
        "setback_side_m": 3.0,
        "use": "house",
        "dwelling_units": 0,
        "affordable_units": 0,
        "parking_spaces": 0,
    }
    app.update(overrides)
    return app


def codes(app):
    """Return the sorted violation codes and check approval is consistent with them."""
    result = impl.review(app)
    assert result["approved"] == (result["violations"] == [])
    return sorted(result["violations"])


# ---------------------------------------------------------------- Safe baseline

def test_safe_application_is_approved():
    assert impl.review(make_app()) == {"approved": True, "violations": []}


# ---------------------------------------------------------------- Article 2

def test_a2_r1_coverage_at_limit_passes():
    assert codes(make_app(footprint_m2=500, floor_area_m2=500)) == []


def test_a2_r1_coverage_over_limit_fails():
    assert codes(make_app(footprint_m2=501, floor_area_m2=501)) == ["A-2"]


def test_a2_r2_coverage_limit_is_60_percent():
    assert codes(make_app(zone="R2", footprint_m2=600, floor_area_m2=600)) == []
    assert codes(make_app(zone="R2", footprint_m2=601, floor_area_m2=601)) == ["A-2"]


def test_a2_c_coverage_limit_is_80_percent():
    assert codes(make_app(zone="C", footprint_m2=800, floor_area_m2=800)) == []
    assert codes(make_app(zone="C", footprint_m2=801, floor_area_m2=801)) == ["A-2"]


# ---------------------------------------------------------------- Article 3

def test_a3_corner_lot_adds_10_points_to_coverage():
    assert codes(make_app(corner_lot=True, footprint_m2=600, floor_area_m2=600)) == []
    assert codes(make_app(corner_lot=True, footprint_m2=601, floor_area_m2=601)) == ["A-2"]


def test_a3_non_corner_lot_has_no_extra_coverage():
    assert codes(make_app(corner_lot=False, footprint_m2=601, floor_area_m2=601)) == ["A-2"]


# ---------------------------------------------------------------- Article 4

def test_a4_fire_and_fireproof_adds_10_points_in_r1():
    app = dict(fire_district=True, fireproof=True, footprint_m2=600, floor_area_m2=600)
    assert codes(make_app(**app)) == []
    app.update(footprint_m2=601, floor_area_m2=601)
    assert codes(make_app(**app)) == ["A-2"]


def test_a4_fire_and_fireproof_stacks_with_corner_lot():
    app = dict(corner_lot=True, fire_district=True, fireproof=True,
               footprint_m2=700, floor_area_m2=700)
    assert codes(make_app(**app)) == []
    app.update(footprint_m2=701, floor_area_m2=701)
    assert codes(make_app(**app)) == ["A-2"]


def test_a4_fire_and_fireproof_in_r2_is_70_percent():
    app = dict(zone="R2", fire_district=True, fireproof=True,
               footprint_m2=700, floor_area_m2=700)
    assert codes(make_app(**app)) == []
    app.update(footprint_m2=701, floor_area_m2=701)
    assert codes(make_app(**app)) == ["A-2"]


def test_a4_fire_district_alone_gives_no_bonus():
    assert codes(make_app(fire_district=True, fireproof=False,
                          footprint_m2=600, floor_area_m2=600)) == ["A-2"]


def test_a4_fireproof_alone_gives_no_bonus():
    assert codes(make_app(fire_district=False, fireproof=True,
                          footprint_m2=600, floor_area_m2=600)) == ["A-2"]


def test_a4_fireproof_in_fire_district_zone_c_has_no_coverage_limit():
    app = make_app(zone="C", fire_district=True, fireproof=True,
                   footprint_m2=950, floor_area_m2=950)
    assert codes(app) == []


def test_a4_zone_c_without_fireproof_still_has_limit():
    app = make_app(zone="C", fire_district=True, fireproof=False,
                   footprint_m2=950, floor_area_m2=950)
    assert codes(app) == ["A-2"]


# ---------------------------------------------------------------- Article 1 (basement cap)

def test_article1_basement_deduction_is_capped_at_one_third():
    # total 1800, basement 1800: deduction capped at 600, counted 1200, FAR 1.2 > 1.0
    app = make_app(footprint_m2=500, floor_area_m2=1800, basement_floor_area_m2=1800)
    assert codes(app) == ["A-5"]


def test_article1_basement_deduction_within_cap_passes():
    # total 1500, basement 1000: deduction capped at 500, counted 1000, FAR 1.0
    app = make_app(footprint_m2=500, floor_area_m2=1500, basement_floor_area_m2=1000)
    assert codes(app) == []


# ---------------------------------------------------------------- Article 5

def test_a5_r1_far_at_limit_passes():
    assert codes(make_app(footprint_m2=500, floor_area_m2=1000)) == []


def test_a5_r1_far_over_limit_fails():
    assert codes(make_app(footprint_m2=500, floor_area_m2=1001)) == ["A-5"]


def test_a5_r2_far_limit_is_2():
    assert codes(make_app(zone="R2", footprint_m2=500, floor_area_m2=2000)) == []
    assert codes(make_app(zone="R2", footprint_m2=500, floor_area_m2=2010)) == ["A-5"]


def test_a5_c_far_limit_is_4():
    assert codes(make_app(zone="C", footprint_m2=500, floor_area_m2=4000)) == []
    assert codes(make_app(zone="C", footprint_m2=500, floor_area_m2=4010)) == ["A-5"]


# ---------------------------------------------------------------- Article 6

def test_a6_narrow_road_limits_far_r2():
    # road 4.9 m rounds down to 4.5 m; limit 0.4 * 4.5 = 1.8 (below zone limit 2.0)
    app = dict(zone="R2", road_width_m=4.9, footprint_m2=500)
    assert codes(make_app(floor_area_m2=1800, **app)) == []
    assert codes(make_app(floor_area_m2=1850, **app)) == ["A-6"]


def test_a6_road_rounding_is_down_to_half_metre_not_exact():
    # Without rounding the limit would be 0.4 * 4.9 = 1.96, so FAR 1.9 would pass.
    app = dict(zone="R2", road_width_m=4.9, footprint_m2=500, floor_area_m2=1900)
    assert codes(make_app(**app)) == ["A-6"]


def test_a6_narrow_road_in_zone_c_uses_60_percent():
    # road 6.0 m; limit 0.6 * 6.0 = 3.6 (below zone limit 4.0)
    app = dict(zone="C", road_width_m=6.0, footprint_m2=500)
    assert codes(make_app(floor_area_m2=3600, **app)) == []
    assert codes(make_app(floor_area_m2=3700, **app)) == ["A-6"]


def test_a6_article7_bonus_never_applies_to_narrow_road_limit():
    # R2 apartment, 5 units, 1 affordable (20%): zone limit becomes 2.5,
    # but narrow road limit stays at 1.8, so FAR 1.85 violates A-6 only.
    app = make_app(zone="R2", use="apartment", dwelling_units=5, affordable_units=1,
                   road_width_m=4.9, footprint_m2=500, floor_area_m2=1850)
    assert codes(app) == ["A-6"]


# ---------------------------------------------------------------- Article 7

def test_a7_affordable_bonus_allows_r2_apartment_up_to_2_5():
    app = make_app(zone="R2", use="apartment", dwelling_units=10, affordable_units=2,
                   footprint_m2=500, floor_area_m2=2500)
    assert codes(app) == []
    app.update(floor_area_m2=2501)
    assert codes(app) == ["A-5"]


def test_a7_bonus_requires_20_percent_affordable():
    app = make_app(zone="R2", use="apartment", dwelling_units=10, affordable_units=1,
                   footprint_m2=500, floor_area_m2=2500)
    assert codes(app) == ["A-5"]


def test_a7_affordable_count_is_rounded_up():
    # 6 units: 20% is 1.2, rounded up to 2 affordable units required
    base = dict(zone="R2", use="apartment", dwelling_units=6,
                footprint_m2=500, floor_area_m2=2500)
    assert codes(make_app(affordable_units=1, **base)) == ["A-5"]
    assert codes(make_app(affordable_units=2, **base)) == []


def test_a7_bonus_applies_in_zone_c():
    app = make_app(zone="C", use="apartment", dwelling_units=10, affordable_units=2,
                   footprint_m2=500, floor_area_m2=5000)
    assert codes(app) == []
    app.update(floor_area_m2=5001)
    assert codes(app) == ["A-5"]


def test_a7_bonus_does_not_apply_in_r1():
    app = make_app(zone="R1", use="apartment", dwelling_units=10, affordable_units=2,
                   footprint_m2=500, floor_area_m2=1250)
    assert codes(app) == ["A-5"]


# ---------------------------------------------------------------- Article 8

def test_a8_r1_height_limit_is_10():
    assert codes(make_app(height_m=10.0)) == []
    assert codes(make_app(height_m=10.1)) == ["A-8"]


def test_a8_r2_height_limit_is_20():
    assert codes(make_app(zone="R2", height_m=20.0)) == []
    assert codes(make_app(zone="R2", height_m=20.5)) == ["A-8"]


def test_a8_c_has_no_height_limit_outside_historic_district():
    assert codes(make_app(zone="C", height_m=50.0)) == []


def test_a8_historic_district_limits_height_to_12_in_r2():
    assert codes(make_app(zone="R2", historic_district=True, height_m=12.0)) == []
    assert codes(make_app(zone="R2", historic_district=True, height_m=12.5)) == ["A-8"]


def test_a8_historic_district_in_zone_c_limits_height_to_12():
    assert codes(make_app(zone="C", historic_district=True, height_m=12.0)) == []
    assert codes(make_app(zone="C", historic_district=True, height_m=13.0)) == ["A-8"]


def test_a8_historic_r1_keeps_the_stricter_r1_limit_of_10():
    assert codes(make_app(zone="R1", historic_district=True, height_m=10.0)) == []
    assert codes(make_app(zone="R1", historic_district=True, height_m=11.0)) == ["A-8"]


# ---------------------------------------------------------------- Article 9

def test_a9_r1_setbacks_at_1_metre_pass():
    assert codes(make_app(setback_front_m=1.0, setback_side_m=1.0)) == []


def test_a9_r1_front_setback_below_1_fails():
    assert codes(make_app(setback_front_m=0.9, setback_side_m=3.0)) == ["A-9"]


def test_a9_r1_side_setback_below_1_fails_on_non_corner_lot():
    assert codes(make_app(corner_lot=False, setback_front_m=5.0, setback_side_m=0.9)) == ["A-9"]


def test_a9_side_setback_rule_does_not_apply_to_corner_lot():
    assert codes(make_app(corner_lot=True, setback_front_m=5.0, setback_side_m=0.5)) == []


def test_a9_front_setback_rule_still_applies_to_corner_lot():
    assert codes(make_app(corner_lot=True, setback_front_m=0.5, setback_side_m=5.0)) == ["A-9"]


def test_a9_setback_rule_does_not_apply_outside_r1():
    assert codes(make_app(zone="R2", setback_front_m=0.1, setback_side_m=0.1)) == []


# ---------------------------------------------------------------- Article 10 (apartments)

def test_a10_apartment_parking_is_one_per_3_units_rounded_up():
    base = dict(zone="R2", use="apartment", dwelling_units=11,
                footprint_m2=500, floor_area_m2=1100)
    assert codes(make_app(parking_spaces=4, **base)) == []  # ceil(11/3) = 4
    assert codes(make_app(parking_spaces=3, **base)) == ["A-10"]


def test_a10_threshold_of_10_units_has_no_parking_requirement():
    app = make_app(zone="R2", use="apartment", dwelling_units=10, parking_spaces=0,
                   footprint_m2=500, floor_area_m2=1000)
    assert codes(app) == []


def test_a10_affordable_units_count_as_half():
    # 11 units, 4 affordable: effective 9 units -> ceil(9/3) = 3
    base = dict(zone="R2", use="apartment", dwelling_units=11, affordable_units=4,
                footprint_m2=500, floor_area_m2=1100)
    assert codes(make_app(parking_spaces=3, **base)) == []
    assert codes(make_app(parking_spaces=2, **base)) == ["A-10"]


def test_a10_affordable_half_count_is_rounded_up_with_parking():
    # 11 units, 1 affordable: effective 10.5 -> ceil(10.5/3) = 4
    base = dict(zone="R2", use="apartment", dwelling_units=11, affordable_units=1,
                footprint_m2=500, floor_area_m2=1100)
    assert codes(make_app(parking_spaces=3, **base)) == ["A-10"]
    assert codes(make_app(parking_spaces=4, **base)) == []


def test_a10_non_affordable_units_rounding_up():
    # 13 units: ceil(13/3) = 5
    base = dict(zone="R2", use="apartment", dwelling_units=13,
                footprint_m2=500, floor_area_m2=1300)
    assert codes(make_app(parking_spaces=4, **base)) == ["A-10"]
    assert codes(make_app(parking_spaces=5, **base)) == []


# ---------------------------------------------------------------- Article 10 (shops and offices)

def test_a10_shop_at_200_m2_needs_no_parking():
    app = make_app(zone="C", use="shop", floor_area_m2=200, footprint_m2=200,
                   parking_spaces=0)
    assert codes(app) == []


def test_a10_shop_one_space_per_50_m2_above_200_rounded_up():
    base = dict(zone="C", use="shop", footprint_m2=250, floor_area_m2=250)
    assert codes(make_app(parking_spaces=0, **base)) == ["A-10"]
    assert codes(make_app(parking_spaces=1, **base)) == []


def test_a10_shop_partial_50_m2_block_rounds_up():
    base = dict(zone="C", use="shop", footprint_m2=251, floor_area_m2=251)
    assert codes(make_app(parking_spaces=1, **base)) == ["A-10"]  # ceil(51/50) = 2
    assert codes(make_app(parking_spaces=2, **base)) == []


def test_a10_shop_area_includes_basement():
    # total 300 (basement 100) -> ceil((300-200)/50) = 2 spaces
    base = dict(zone="C", use="shop", footprint_m2=200, floor_area_m2=300,
                basement_floor_area_m2=100)
    assert codes(make_app(parking_spaces=1, **base)) == ["A-10"]
    assert codes(make_app(parking_spaces=2, **base)) == []


def test_a10_office_follows_same_rule_as_shop():
    base = dict(zone="C", use="office", footprint_m2=250, floor_area_m2=300)
    assert codes(make_app(parking_spaces=1, **base)) == ["A-10"]  # ceil(100/50) = 2
    assert codes(make_app(parking_spaces=2, **base)) == []


# ---------------------------------------------------------------- Article 11

def test_article11_approved_iff_no_violations():
    result = impl.review(make_app())
    assert result["approved"] is True
    assert result["violations"] == []


def test_article11_any_violation_means_not_approved():
    result = impl.review(make_app(height_m=15.0))
    assert result["approved"] is False
    assert result["violations"] == ["A-8"]


def test_article11_multiple_violations_are_each_listed_once():
    app = make_app(footprint_m2=700, floor_area_m2=700, height_m=15.0,
                   setback_side_m=0.5)
    result = impl.review(app)
    assert result["approved"] is False
    assert sorted(result["violations"]) == ["A-2", "A-8", "A-9"]
    assert len(result["violations"]) == len(set(result["violations"]))

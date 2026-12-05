import pytest

import impl


def make_app(**overrides):
    """An application far inside every limit; tests change only what they need."""
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 200,
        "floor_area_m2": 400,
        "height_m": 6.0,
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


def violations(**overrides):
    return impl.review(make_app(**overrides))["violations"]


def assert_ok(**overrides):
    result = impl.review(make_app(**overrides))
    assert result == {"approved": True, "violations": []}


def assert_only(article, **overrides):
    result = impl.review(make_app(**overrides))
    assert result == {"approved": False, "violations": [article]}


# ---------------------------------------------------------------- baseline

@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_safe_application_is_approved(zone):
    assert_ok(zone=zone)


def test_result_shape():
    result = impl.review(make_app())
    assert set(result) == {"approved", "violations"}
    assert isinstance(result["approved"], bool)
    assert isinstance(result["violations"], list)


def test_review_does_not_mutate_application():
    app = make_app()
    before = dict(app)
    impl.review(app)
    assert app == before


# ---------------------------------------------------------------- Article 2

@pytest.mark.parametrize(
    "zone, footprint",
    [("R1", 500), ("R2", 600), ("C", 800)],
)
def test_a2_coverage_exactly_at_limit_is_allowed(zone, footprint):
    # floor area kept small enough for every zone's FAR
    assert_ok(zone=zone, footprint_m2=footprint, floor_area_m2=footprint)


@pytest.mark.parametrize(
    "zone, footprint",
    [("R1", 501), ("R2", 601), ("C", 801)],
)
def test_a2_coverage_just_over_limit_is_violation(zone, footprint):
    assert_only("A-2", zone=zone, footprint_m2=footprint, floor_area_m2=footprint)


def test_a2_uses_lot_area_as_denominator():
    # 150 / 300 = 50% -> ok; 151 / 300 > 50% -> violation
    assert_ok(lot_area_m2=300, footprint_m2=150, floor_area_m2=150)
    assert_only("A-2", lot_area_m2=300, footprint_m2=151, floor_area_m2=151)


def test_a2_non_round_lot_area_boundary():
    # 333 * 50% = 166.5 -> 166 ok, 167 over
    assert_ok(lot_area_m2=333, footprint_m2=166, floor_area_m2=166)
    assert_only("A-2", lot_area_m2=333, footprint_m2=167, floor_area_m2=167)


# ---------------------------------------------------------------- Article 3

@pytest.mark.parametrize(
    "zone, footprint",
    [("R1", 550), ("R2", 660), ("C", 880)],
)
def test_a3_corner_lot_raises_coverage_limit(zone, footprint):
    # Over the plain Article 2 limit, but inside the corner-lot limit.
    assert "A-2" in violations(zone=zone, footprint_m2=footprint, floor_area_m2=footprint)
    assert_ok(zone=zone, footprint_m2=footprint, floor_area_m2=footprint, corner_lot=True)


@pytest.mark.parametrize(
    "zone, footprint",
    [("R1", 601), ("R2", 701), ("C", 901)],
)
def test_a3_corner_lot_still_has_a_limit(zone, footprint):
    assert_only(
        "A-2", zone=zone, footprint_m2=footprint, floor_area_m2=footprint, corner_lot=True
    )


def test_a3_corner_lot_does_not_change_safe_application():
    assert_ok(corner_lot=True)


def test_a3_corner_lot_does_not_relax_floor_area_ratio():
    assert_only("A-4", floor_area_m2=1001, corner_lot=True)


# ---------------------------------------------------------------- Article 4

@pytest.mark.parametrize(
    "zone, floor_area",
    [("R1", 1000), ("R2", 2000), ("C", 4000)],
)
def test_a4_far_exactly_at_limit_is_allowed(zone, floor_area):
    assert_ok(zone=zone, floor_area_m2=floor_area)


@pytest.mark.parametrize(
    "zone, floor_area",
    [("R1", 1001), ("R2", 2001), ("C", 4001)],
)
def test_a4_far_just_over_limit_is_violation(zone, floor_area):
    assert_only("A-4", zone=zone, floor_area_m2=floor_area)


def test_a4_uses_lot_area_as_denominator():
    assert_ok(lot_area_m2=250, footprint_m2=50, floor_area_m2=250)
    assert_only("A-4", lot_area_m2=250, footprint_m2=50, floor_area_m2=251)


# ---------------------------------------------------------------- Article 5

def test_a5_r1_narrow_road_caps_far():
    # 2 m * 40% = 80%
    assert_ok(road_width_m=2.0, floor_area_m2=800)
    assert_only("A-5", road_width_m=2.0, floor_area_m2=801)


def test_a5_r2_narrow_road_caps_far():
    # 4 m * 40% = 160%
    assert_ok(zone="R2", road_width_m=4.0, floor_area_m2=1600)
    assert_only("A-5", zone="R2", road_width_m=4.0, floor_area_m2=1601)


def test_a5_c_narrow_road_caps_far():
    # 5 m * 60% = 300%
    assert_ok(zone="C", road_width_m=5.0, floor_area_m2=3000)
    assert_only("A-5", zone="C", road_width_m=5.0, floor_area_m2=3001)


def test_a5_c_uses_60_percent_not_40():
    # 5 m * 40% would be 200%; C allows 300%.
    assert_ok(zone="C", road_width_m=5.0, floor_area_m2=2500)


def test_a5_fractional_road_width():
    # 4.5 m * 40% = 180%
    assert_ok(zone="R2", road_width_m=4.5, floor_area_m2=1800)
    assert_only("A-5", zone="R2", road_width_m=4.5, floor_area_m2=1801)


def test_a5_does_not_apply_at_exactly_12_m():
    assert_ok(zone="R2", road_width_m=12.0, floor_area_m2=2000)
    assert_ok(zone="C", road_width_m=12.0, floor_area_m2=4000)


def test_a5_does_not_apply_to_wide_roads():
    assert_ok(zone="C", road_width_m=30.0, floor_area_m2=4000)


def test_a5_narrow_road_with_generous_cap_is_not_violated():
    # 11 m * 60% = 660% > 400%, so only Article 4 binds.
    assert_ok(zone="C", road_width_m=11.0, floor_area_m2=4000)
    assert_only("A-4", zone="C", road_width_m=11.0, floor_area_m2=4001)


def test_a5_and_a4_reported_together():
    # R2, 4 m road: cap 160%; FAR 201% breaks both articles.
    assert violations(zone="R2", road_width_m=4.0, floor_area_m2=2001) == ["A-4", "A-5"]


def test_a5_does_not_fire_on_small_building():
    assert_ok(road_width_m=4.0)


# ---------------------------------------------------------------- Article 6

@pytest.mark.parametrize("zone, height", [("R1", 10.0), ("R2", 20.0)])
def test_a6_height_exactly_at_limit_is_allowed(zone, height):
    assert_ok(zone=zone, height_m=height)


@pytest.mark.parametrize("zone, height", [("R1", 10.1), ("R2", 20.1)])
def test_a6_height_over_limit_is_violation(zone, height):
    assert_only("A-6", zone=zone, height_m=height)


def test_a6_r2_allows_more_than_r1():
    assert_ok(zone="R2", height_m=15.0)
    assert_only("A-6", zone="R1", height_m=15.0)


def test_a6_no_height_limit_in_commercial():
    assert_ok(zone="C", height_m=150.0)


# ---------------------------------------------------------------- Article 7

def test_a7_setbacks_exactly_one_metre_are_allowed():
    assert_ok(setback_front_m=1.0, setback_side_m=1.0)


def test_a7_front_setback_too_small():
    assert_only("A-7", setback_front_m=0.9)


def test_a7_side_setback_too_small():
    assert_only("A-7", setback_side_m=0.9)


def test_a7_both_setbacks_too_small_reported_once():
    assert_only("A-7", setback_front_m=0.0, setback_side_m=0.0)


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_a7_only_applies_in_r1(zone):
    assert_ok(zone=zone, setback_front_m=0.0, setback_side_m=0.0)


# ---------------------------------------------------------------- Article 8

@pytest.mark.parametrize(
    "units, required",
    [(11, 4), (12, 4), (13, 5), (15, 5), (16, 6), (30, 10), (31, 11)],
)
def test_a8_parking_requirement_rounds_up(units, required):
    assert_ok(use="apartment", dwelling_units=units, parking_spaces=required)
    assert_only(
        "A-8", use="apartment", dwelling_units=units, parking_spaces=required - 1
    )


def test_a8_more_parking_than_required_is_fine():
    assert_ok(use="apartment", dwelling_units=12, parking_spaces=50)


def test_a8_exactly_ten_units_needs_no_parking():
    assert_ok(use="apartment", dwelling_units=10, parking_spaces=0)


def test_a8_small_apartment_needs_no_parking():
    assert_ok(use="apartment", dwelling_units=3, parking_spaces=0)


def test_a8_eleven_units_with_no_parking_is_violation():
    assert_only("A-8", use="apartment", dwelling_units=11, parking_spaces=0)


@pytest.mark.parametrize("use", ["house", "shop", "office"])
def test_a8_only_applies_to_apartments(use):
    assert_ok(use=use, dwelling_units=20, parking_spaces=0)


@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_a8_applies_in_every_zone(zone):
    assert_only(
        "A-8", zone=zone, use="apartment", dwelling_units=12, parking_spaces=3
    )


# ---------------------------------------------------------------- Article 9

def test_a9_every_violation_reported_in_article_order():
    result = impl.review(
        make_app(
            zone="R1",
            footprint_m2=900,       # A-2
            floor_area_m2=3000,     # A-4, A-5
            road_width_m=4.0,
            height_m=30.0,          # A-6
            setback_front_m=0.5,    # A-7
            use="apartment",
            dwelling_units=30,
            parking_spaces=1,       # A-8
        )
    )
    assert result["approved"] is False
    assert result["violations"] == ["A-2", "A-4", "A-5", "A-6", "A-7", "A-8"]


def test_a9_two_independent_violations():
    assert violations(height_m=11.0, setback_side_m=0.2) == ["A-6", "A-7"]


def test_a9_violations_only_use_articles_2_to_8_and_no_duplicates():
    result = impl.review(
        make_app(footprint_m2=900, floor_area_m2=3000, height_m=30.0, corner_lot=True)
    )
    allowed = {"A-2", "A-4", "A-5", "A-6", "A-7", "A-8"}
    assert set(result["violations"]) <= allowed
    assert len(result["violations"]) == len(set(result["violations"]))


@pytest.mark.parametrize(
    "overrides",
    [
        {},
        {"footprint_m2": 501, "floor_area_m2": 501},
        {"floor_area_m2": 1001},
        {"road_width_m": 2.0, "floor_area_m2": 900},
        {"height_m": 12.0},
        {"setback_front_m": 0.5},
        {"use": "apartment", "dwelling_units": 20, "parking_spaces": 2},
        {"zone": "C", "height_m": 99.0, "setback_front_m": 0.0},
    ],
)
def test_a9_approved_if_and_only_if_no_violations(overrides):
    result = impl.review(make_app(**overrides))
    assert result["approved"] == (len(result["violations"]) == 0)

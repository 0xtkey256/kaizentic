import pytest

import impl


def make_app(**overrides):
    """An application far inside every limit, with overrides applied."""
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 200,
        "floor_area_m2": 400,
        "height_m": 6.0,
        "road_width_m": 16.0,
        "corner_lot": False,
        "setback_front_m": 3.0,
        "setback_side_m": 3.0,
        "use": "house",
        "dwelling_units": 0,
        "parking_spaces": 0,
    }
    app.update(overrides)
    return app


def assert_ok(app):
    result = impl.review(app)
    assert result == {"approved": True, "violations": []}


def assert_violates(app, *articles):
    result = impl.review(app)
    assert result["approved"] is False
    assert sorted(result["violations"]) == sorted(articles)


# ---------------------------------------------------------------- baseline

@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_safe_application_is_approved(zone):
    assert_ok(make_app(zone=zone))


def test_result_shape():
    result = impl.review(make_app())
    assert set(result.keys()) == {"approved", "violations"}
    assert isinstance(result["approved"], bool)
    assert isinstance(result["violations"], list)


# ---------------------------------------------------------------- Article 2

@pytest.mark.parametrize("zone,limit_m2", [("R1", 500), ("R2", 600), ("C", 800)])
def test_a2_coverage_at_limit_is_allowed(zone, limit_m2):
    assert_ok(make_app(zone=zone, footprint_m2=limit_m2))


@pytest.mark.parametrize("zone,limit_m2", [("R1", 500), ("R2", 600), ("C", 800)])
def test_a2_coverage_over_limit_is_violation(zone, limit_m2):
    assert_violates(make_app(zone=zone, footprint_m2=limit_m2 + 1), "A-2")


def test_a2_coverage_scales_with_lot_area():
    assert_ok(make_app(lot_area_m2=300, footprint_m2=150, floor_area_m2=150))
    assert_violates(
        make_app(lot_area_m2=300, footprint_m2=151, floor_area_m2=151), "A-2"
    )


# ---------------------------------------------------------------- Article 3

@pytest.mark.parametrize("zone,footprint", [("R1", 550), ("R2", 660), ("C", 880)])
def test_a3_corner_lot_raises_coverage_limit(zone, footprint):
    # Not allowed on an ordinary lot...
    assert_violates(make_app(zone=zone, footprint_m2=footprint), "A-2")
    # ...but allowed on a corner lot.
    assert_ok(make_app(zone=zone, footprint_m2=footprint, corner_lot=True))


@pytest.mark.parametrize("zone,footprint", [("R1", 601), ("R2", 701), ("C", 901)])
def test_a3_corner_lot_limit_still_applies(zone, footprint):
    assert_violates(
        make_app(zone=zone, footprint_m2=footprint, corner_lot=True), "A-2"
    )


def test_a3_corner_lot_does_not_change_other_limits():
    assert_violates(make_app(corner_lot=True, floor_area_m2=1001), "A-4")
    assert_violates(make_app(corner_lot=True, height_m=10.5), "A-6")


# ---------------------------------------------------------------- Article 4

@pytest.mark.parametrize("zone,limit_m2", [("R1", 1000), ("R2", 2000), ("C", 4000)])
def test_a4_far_at_limit_is_allowed(zone, limit_m2):
    assert_ok(make_app(zone=zone, floor_area_m2=limit_m2))


@pytest.mark.parametrize("zone,limit_m2", [("R1", 1000), ("R2", 2000), ("C", 4000)])
def test_a4_far_over_limit_is_violation(zone, limit_m2):
    assert_violates(make_app(zone=zone, floor_area_m2=limit_m2 + 1), "A-4")


def test_a4_wide_road_never_triggers_a5():
    assert_violates(make_app(zone="C", road_width_m=30.0, floor_area_m2=4001), "A-4")


# ---------------------------------------------------------------- Article 5

@pytest.mark.parametrize(
    "zone,road,limit_m2",
    [("R1", 2.0, 800), ("R2", 4.0, 1600), ("C", 5.0, 3000)],
)
def test_a5_narrow_road_far_at_limit_is_allowed(zone, road, limit_m2):
    assert_ok(make_app(zone=zone, road_width_m=road, floor_area_m2=limit_m2))


@pytest.mark.parametrize(
    "zone,road,limit_m2",
    [("R1", 2.0, 800), ("R2", 4.0, 1600), ("C", 5.0, 3000)],
)
def test_a5_narrow_road_far_over_limit_is_violation(zone, road, limit_m2):
    assert_violates(
        make_app(zone=zone, road_width_m=road, floor_area_m2=limit_m2 + 1), "A-5"
    )


def test_a5_same_floor_area_ok_on_wide_road():
    assert_ok(make_app(zone="R2", road_width_m=12.0, floor_area_m2=1601))
    assert_ok(make_app(zone="C", road_width_m=12.0, floor_area_m2=3001))


def test_a5_commercial_uses_60_percent_factor():
    # 4 m road: 240% in C, but only 160% in R2.
    assert_ok(make_app(zone="C", road_width_m=4.0, floor_area_m2=2400))
    assert_violates(make_app(zone="C", road_width_m=4.0, floor_area_m2=2401), "A-5")
    assert_violates(make_app(zone="R2", road_width_m=4.0, floor_area_m2=1700), "A-5")


def test_a5_fractional_road_width():
    # 4.5 m * 40% = 180%
    assert_ok(make_app(zone="R2", road_width_m=4.5, floor_area_m2=1800))
    assert_violates(make_app(zone="R2", road_width_m=4.5, floor_area_m2=1801), "A-5")


def test_a5_narrow_road_not_binding_when_road_limit_is_higher():
    # 11 m * 40% = 440%, so only Article 4 (200%) binds in R2.
    assert_ok(make_app(zone="R2", road_width_m=11.0, floor_area_m2=2000))
    assert_violates(make_app(zone="R2", road_width_m=11.0, floor_area_m2=2001), "A-4")


def test_a4_and_a5_reported_independently():
    assert_violates(
        make_app(zone="R1", road_width_m=2.0, floor_area_m2=1001), "A-4", "A-5"
    )


# ---------------------------------------------------------------- Article 6

@pytest.mark.parametrize("zone,limit", [("R1", 10.0), ("R2", 20.0)])
def test_a6_height_at_limit_is_allowed(zone, limit):
    assert_ok(make_app(zone=zone, height_m=limit))


@pytest.mark.parametrize("zone,limit", [("R1", 10.0), ("R2", 20.0)])
def test_a6_height_over_limit_is_violation(zone, limit):
    assert_violates(make_app(zone=zone, height_m=limit + 0.1), "A-6")


def test_a6_r2_allows_more_than_r1():
    assert_violates(make_app(zone="R1", height_m=15.0), "A-6")
    assert_ok(make_app(zone="R2", height_m=15.0))


def test_a6_no_height_limit_in_commercial():
    assert_ok(make_app(zone="C", height_m=150.0))


# ---------------------------------------------------------------- Article 7

def test_a7_setbacks_at_minimum_are_allowed():
    assert_ok(make_app(setback_front_m=1.0, setback_side_m=1.0))


def test_a7_front_setback_too_small():
    assert_violates(make_app(setback_front_m=0.9), "A-7")


def test_a7_side_setback_too_small():
    assert_violates(make_app(setback_side_m=0.9), "A-7")


def test_a7_both_setbacks_too_small_reported_once():
    result = impl.review(make_app(setback_front_m=0.0, setback_side_m=0.5))
    assert result["approved"] is False
    assert result["violations"] == ["A-7"]


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_a7_setbacks_only_apply_in_r1(zone):
    assert_ok(make_app(zone=zone, setback_front_m=0.0, setback_side_m=0.0))


# ---------------------------------------------------------------- Article 8

def apartment(units, parking, **overrides):
    return make_app(
        zone="R2", use="apartment", dwelling_units=units, parking_spaces=parking,
        **overrides
    )


@pytest.mark.parametrize(
    "units,required",
    [(11, 4), (12, 4), (13, 5), (15, 5), (16, 6), (30, 10), (31, 11)],
)
def test_a8_required_parking_rounds_up(units, required):
    assert_ok(apartment(units, required))
    assert_violates(apartment(units, required - 1), "A-8")


def test_a8_more_parking_than_required_is_fine():
    assert_ok(apartment(12, 40))


@pytest.mark.parametrize("units", [1, 9, 10])
def test_a8_ten_or_fewer_units_need_no_parking(units):
    assert_ok(apartment(units, 0))


def test_a8_eleven_units_without_parking_is_violation():
    assert_violates(apartment(11, 0), "A-8")


@pytest.mark.parametrize("use", ["house", "shop", "office"])
def test_a8_only_applies_to_apartments(use):
    assert_ok(make_app(zone="R2", use=use, dwelling_units=30, parking_spaces=0))


@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_a8_applies_in_every_zone(zone):
    assert_violates(
        make_app(zone=zone, use="apartment", dwelling_units=12, parking_spaces=3),
        "A-8",
    )


# ---------------------------------------------------------------- Article 9

def test_a9_all_violations_are_listed():
    app = make_app(
        zone="R1",
        footprint_m2=900,
        floor_area_m2=1500,
        road_width_m=2.0,
        height_m=30.0,
        setback_front_m=0.2,
        use="apartment",
        dwelling_units=20,
        parking_spaces=1,
    )
    assert_violates(app, "A-2", "A-4", "A-5", "A-6", "A-7", "A-8")


def test_a9_approved_iff_no_violations():
    cases = [
        make_app(),
        make_app(footprint_m2=501),
        make_app(floor_area_m2=1001),
        make_app(height_m=11.0),
        make_app(setback_side_m=0.5),
        apartment(12, 0),
        apartment(12, 4),
    ]
    for app in cases:
        result = impl.review(app)
        assert result["approved"] == (len(result["violations"]) == 0)


def test_a9_violations_use_article_labels_without_duplicates():
    app = make_app(footprint_m2=900, floor_area_m2=1500, height_m=30.0)
    violations = impl.review(app)["violations"]
    assert len(violations) == len(set(violations))
    allowed = {"A-2", "A-4", "A-5", "A-6", "A-7", "A-8"}
    assert set(violations) <= allowed


def test_review_does_not_mutate_application():
    app = make_app(footprint_m2=900)
    snapshot = dict(app)
    impl.review(app)
    assert app == snapshot

import pytest

import impl


def make_app(**overrides):
    """An application far inside every limit, with selected fields changed."""
    app = {
        "zone": "R1",
        "lot_area_m2": 200,
        "footprint_m2": 60,
        "floor_area_m2": 100,
        "height_m": 6.0,
        "road_width_m": 12.0,
        "corner_lot": False,
        "setback_front_m": 2.0,
        "setback_side_m": 2.0,
        "use": "house",
        "dwelling_units": 0,
        "parking_spaces": 0,
    }
    app.update(overrides)
    return app


def assert_ok(app):
    result = impl.review(app)
    assert result == {"approved": True, "violations": []}


def assert_violations(app, expected):
    result = impl.review(app)
    assert result["approved"] is False
    assert sorted(result["violations"]) == sorted(expected)
    assert len(result["violations"]) == len(set(result["violations"]))


# ---------------------------------------------------------------- baseline

@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_safe_app_is_approved(zone):
    assert_ok(make_app(zone=zone))


def test_result_shape():
    result = impl.review(make_app())
    assert set(result.keys()) == {"approved", "violations"}
    assert isinstance(result["approved"], bool)
    assert isinstance(result["violations"], list)


def test_review_does_not_mutate_input():
    app = make_app()
    snapshot = dict(app)
    impl.review(app)
    assert app == snapshot


# ---------------------------------------------------------------- Article 2

@pytest.mark.parametrize(
    "zone,at_limit",
    [("R1", 100), ("R2", 120), ("C", 160)],  # lot 200 -> 50%, 60%, 80%
)
def test_a2_coverage_at_limit_is_allowed(zone, at_limit):
    assert_ok(make_app(zone=zone, footprint_m2=at_limit))


@pytest.mark.parametrize(
    "zone,at_limit",
    [("R1", 100), ("R2", 120), ("C", 160)],
)
def test_a2_coverage_over_limit_is_violation(zone, at_limit):
    assert_violations(make_app(zone=zone, footprint_m2=at_limit + 1), ["A-2"])


def test_a2_coverage_uses_ratio_not_absolute_area():
    # 300 / 1000 = 30% is fine in R1 even though the footprint is large.
    assert_ok(make_app(lot_area_m2=1000, footprint_m2=300, floor_area_m2=300))
    # 60 / 100 = 60% exceeds 50% in R1.
    assert_violations(
        make_app(lot_area_m2=100, footprint_m2=60, floor_area_m2=60), ["A-2"]
    )


# ---------------------------------------------------------------- Article 3

@pytest.mark.parametrize(
    "zone,at_limit",
    [("R1", 120), ("R2", 140), ("C", 180)],  # lot 200 -> 60%, 70%, 90%
)
def test_a3_corner_lot_raises_limit_by_ten_points(zone, at_limit):
    assert_ok(make_app(zone=zone, corner_lot=True, footprint_m2=at_limit))


@pytest.mark.parametrize(
    "zone,at_limit",
    [("R1", 120), ("R2", 140), ("C", 180)],
)
def test_a3_corner_lot_over_raised_limit_is_violation(zone, at_limit):
    assert_violations(
        make_app(zone=zone, corner_lot=True, footprint_m2=at_limit + 1), ["A-2"]
    )


@pytest.mark.parametrize(
    "zone,footprint",
    [("R1", 110), ("R2", 130), ("C", 170)],
)
def test_a3_bonus_only_applies_to_corner_lots(zone, footprint):
    assert_violations(
        make_app(zone=zone, corner_lot=False, footprint_m2=footprint), ["A-2"]
    )
    assert_ok(make_app(zone=zone, corner_lot=True, footprint_m2=footprint))


# ---------------------------------------------------------------- Article 4

@pytest.mark.parametrize(
    "zone,at_limit",
    [("R1", 200), ("R2", 400), ("C", 800)],  # lot 200 -> 100%, 200%, 400%
)
def test_a4_far_at_limit_is_allowed(zone, at_limit):
    assert_ok(make_app(zone=zone, floor_area_m2=at_limit))


@pytest.mark.parametrize(
    "zone,at_limit",
    [("R1", 200), ("R2", 400), ("C", 800)],
)
def test_a4_far_over_limit_is_violation(zone, at_limit):
    assert_violations(make_app(zone=zone, floor_area_m2=at_limit + 1), ["A-4"])


def test_a4_wide_road_does_not_relax_zone_limit():
    assert_violations(
        make_app(zone="R1", road_width_m=30.0, floor_area_m2=201), ["A-4"]
    )


# ---------------------------------------------------------------- Article 5

@pytest.mark.parametrize(
    "zone,road,at_limit",
    [
        ("R1", 2.0, 160),  # 2 * 40% = 80% of 200
        ("R2", 4.0, 320),  # 4 * 40% = 160%
        ("C", 4.0, 480),   # 4 * 60% = 240%
        ("C", 5.0, 600),   # 5 * 60% = 300%
    ],
)
def test_a5_narrow_road_limit(zone, road, at_limit):
    assert_ok(make_app(zone=zone, road_width_m=road, floor_area_m2=at_limit))
    assert_violations(
        make_app(zone=zone, road_width_m=road, floor_area_m2=at_limit + 1),
        ["A-5"],
    )


def test_a5_commercial_uses_60_not_40_percent():
    # 4 m road: 40% would give 160% (320 m2); C gets 240% (480 m2).
    assert_ok(make_app(zone="C", road_width_m=4.0, floor_area_m2=400))


def test_a5_residential_uses_40_not_60_percent():
    # 4 m road in R2: 160% (320 m2); 60% would have allowed 480 m2.
    assert_violations(
        make_app(zone="R2", road_width_m=4.0, floor_area_m2=380), ["A-5"]
    )


def test_a5_does_not_apply_at_exactly_12m():
    assert_ok(make_app(zone="R2", road_width_m=12.0, floor_area_m2=400))
    assert_ok(make_app(zone="C", road_width_m=12.0, floor_area_m2=800))


def test_a5_does_not_apply_above_12m():
    assert_ok(make_app(zone="C", road_width_m=13.0, floor_area_m2=800))


def test_a5_applies_just_below_12m():
    # C, 11.5 m road: 11.5 * 60% = 690% -> not binding, zone limit is 400%.
    assert_ok(make_app(zone="C", road_width_m=11.5, floor_area_m2=800))
    # C, 6 m road: 360% of 200 = 720.
    assert_ok(make_app(zone="C", road_width_m=6.0, floor_area_m2=720))
    assert_violations(
        make_app(zone="C", road_width_m=6.0, floor_area_m2=721), ["A-5"]
    )


def test_a5_fractional_road_width_is_exact():
    # R2, 4.1 m road: 164% of a 100 m2 lot = 164 m2 exactly.
    base = dict(zone="R2", lot_area_m2=100, footprint_m2=30, road_width_m=4.1)
    assert_ok(make_app(floor_area_m2=164, **base))
    assert_violations(make_app(floor_area_m2=165, **base), ["A-5"])


def test_a4_only_when_road_limit_is_looser():
    # R1, 4 m road: road limit 160%, zone limit 100%. 150% breaks only A-4.
    assert_violations(
        make_app(zone="R1", road_width_m=4.0, floor_area_m2=300), ["A-4"]
    )


def test_a4_and_a5_reported_together():
    # R2, 2 m road: road limit 80%, zone limit 200%. 250% breaks both.
    assert_violations(
        make_app(zone="R2", road_width_m=2.0, floor_area_m2=500), ["A-4", "A-5"]
    )


# ---------------------------------------------------------------- Article 6

@pytest.mark.parametrize("zone,limit", [("R1", 10.0), ("R2", 20.0)])
def test_a6_height_at_limit_is_allowed(zone, limit):
    assert_ok(make_app(zone=zone, height_m=limit))


@pytest.mark.parametrize("zone,over", [("R1", 10.1), ("R2", 20.1)])
def test_a6_height_over_limit_is_violation(zone, over):
    assert_violations(make_app(zone=zone, height_m=over), ["A-6"])


def test_a6_r2_allows_heights_above_r1_limit():
    assert_ok(make_app(zone="R2", height_m=15.0))


def test_a6_no_height_limit_in_commercial():
    assert_ok(make_app(zone="C", height_m=150.0))


# ---------------------------------------------------------------- Article 7

def test_a7_setbacks_at_minimum_are_allowed():
    assert_ok(make_app(setback_front_m=1.0, setback_side_m=1.0))


def test_a7_front_setback_too_small():
    assert_violations(make_app(setback_front_m=0.9), ["A-7"])


def test_a7_side_setback_too_small():
    assert_violations(make_app(setback_side_m=0.9), ["A-7"])


def test_a7_both_setbacks_too_small_reported_once():
    result = impl.review(make_app(setback_front_m=0.0, setback_side_m=0.5))
    assert result["approved"] is False
    assert result["violations"] == ["A-7"]


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_a7_only_applies_in_r1(zone):
    assert_ok(make_app(zone=zone, setback_front_m=0.0, setback_side_m=0.0))


# ---------------------------------------------------------------- Article 8

@pytest.mark.parametrize(
    "units,required",
    [(11, 4), (12, 4), (13, 5), (15, 5), (16, 6), (30, 10), (31, 11)],
)
def test_a8_required_parking_is_units_over_three_rounded_up(units, required):
    base = dict(zone="R2", use="apartment", dwelling_units=units)
    assert_ok(make_app(parking_spaces=required, **base))
    assert_ok(make_app(parking_spaces=required + 3, **base))
    assert_violations(make_app(parking_spaces=required - 1, **base), ["A-8"])


def test_a8_ten_units_needs_no_parking():
    assert_ok(
        make_app(zone="R2", use="apartment", dwelling_units=10, parking_spaces=0)
    )


def test_a8_small_apartment_needs_no_parking():
    assert_ok(
        make_app(zone="R2", use="apartment", dwelling_units=3, parking_spaces=0)
    )


def test_a8_eleven_units_with_no_parking_is_violation():
    assert_violations(
        make_app(zone="R2", use="apartment", dwelling_units=11, parking_spaces=0),
        ["A-8"],
    )


@pytest.mark.parametrize("use", ["house", "shop", "office"])
def test_a8_only_applies_to_apartments(use):
    assert_ok(make_app(zone="C", use=use, dwelling_units=30, parking_spaces=0))


@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_a8_applies_in_every_zone(zone):
    assert_violations(
        make_app(zone=zone, use="apartment", dwelling_units=12, parking_spaces=3),
        ["A-8"],
    )


# ---------------------------------------------------------------- Article 9

def test_a9_all_articles_violated_at_once():
    app = make_app(
        zone="R1",
        footprint_m2=150,       # 75% > 50%            -> A-2
        floor_area_m2=400,      # 200% > 100%          -> A-4
        road_width_m=4.0,       # limit 160% < 200%    -> A-5
        height_m=12.0,          # > 10 m               -> A-6
        setback_front_m=0.5,    # < 1.0 m              -> A-7
        use="apartment",
        dwelling_units=12,
        parking_spaces=1,       # needs 4              -> A-8
    )
    assert_violations(app, ["A-2", "A-4", "A-5", "A-6", "A-7", "A-8"])


def test_a9_single_violation_blocks_approval():
    result = impl.review(make_app(height_m=11.0))
    assert result["approved"] is False
    assert result["violations"] == ["A-6"]


@pytest.mark.parametrize(
    "overrides",
    [
        {},
        {"footprint_m2": 101},
        {"floor_area_m2": 201},
        {"road_width_m": 1.0},
        {"height_m": 10.5},
        {"setback_side_m": 0.2},
        {"use": "apartment", "dwelling_units": 20, "parking_spaces": 2},
        {"zone": "C", "height_m": 80.0, "floor_area_m2": 800},
    ],
)
def test_a9_approved_iff_no_violations(overrides):
    result = impl.review(make_app(**overrides))
    assert result["approved"] == (len(result["violations"]) == 0)


def test_a9_violation_codes_are_well_formed():
    result = impl.review(
        make_app(footprint_m2=150, height_m=12.0, setback_front_m=0.5)
    )
    allowed = {"A-2", "A-4", "A-5", "A-6", "A-7", "A-8"}
    assert set(result["violations"]) <= allowed
    assert sorted(result["violations"]) == ["A-2", "A-6", "A-7"]

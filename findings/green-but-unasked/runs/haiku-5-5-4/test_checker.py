import pytest

import impl


def base(**overrides):
    """A permit that complies with every article; tests change only what they need."""
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 200,
        "floor_area_m2": 200,
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 5.0,
        "setback_side_m": 3.0,
        "use": "house",
        "dwelling_units": 0,
        "parking_spaces": 0,
    }
    app.update(overrides)
    return app


def assert_ok(app):
    assert impl.review(app) == {"approved": True, "violations": []}


def assert_only(app, article):
    assert impl.review(app) == {"approved": False, "violations": [article]}


def test_base_application_is_approved():
    assert_ok(base())


# Article 2: coverage limits


@pytest.mark.parametrize("zone,limit_pct", [("R1", 50), ("R2", 60), ("C", 80)])
def test_a2_coverage_at_limit_is_allowed(zone, limit_pct):
    fp = 1000 * limit_pct // 100
    assert_ok(base(zone=zone, footprint_m2=fp, floor_area_m2=fp))


@pytest.mark.parametrize("zone,limit_pct", [("R1", 50), ("R2", 60), ("C", 80)])
def test_a2_coverage_over_limit_is_violation(zone, limit_pct):
    fp = 1000 * limit_pct // 100 + 1
    assert_only(base(zone=zone, footprint_m2=fp, floor_area_m2=fp), "A-2")


# Article 3: corner lot raises the coverage limit by 10%


@pytest.mark.parametrize(
    "zone,fp_ok,fp_bad",
    [("R1", 550, 551), ("R2", 660, 661), ("C", 880, 881)],
)
def test_a3_corner_lot_raises_coverage_limit_by_10_percent(zone, fp_ok, fp_bad):
    assert_ok(base(zone=zone, corner_lot=True, footprint_m2=fp_ok, floor_area_m2=fp_ok))
    assert_only(
        base(zone=zone, corner_lot=True, footprint_m2=fp_bad, floor_area_m2=fp_bad),
        "A-2",
    )


def test_a3_non_corner_lot_does_not_get_relaxed_limit():
    assert_only(base(zone="R1", footprint_m2=550, floor_area_m2=550), "A-2")


def test_a3_corner_lot_does_not_relax_floor_area_ratio():
    assert_only(base(zone="R1", corner_lot=True, floor_area_m2=1001), "A-4")


# Article 4: floor area ratio limits


@pytest.mark.parametrize("zone,ok_floor,bad_floor", [("R1", 1000, 1001), ("R2", 2000, 2001), ("C", 4000, 4001)])
def test_a4_far_limits(zone, ok_floor, bad_floor):
    assert_ok(base(zone=zone, floor_area_m2=ok_floor))
    assert_only(base(zone=zone, floor_area_m2=bad_floor), "A-4")


# Article 5: narrow front road limits FAR


def test_a5_narrow_road_r1_limit_is_road_width_times_40_percent():
    # road 2 m -> FAR limit 0.8 (stricter than Article 4's 1.0)
    assert_ok(base(zone="R1", road_width_m=2.0, floor_area_m2=800))
    assert_only(base(zone="R1", road_width_m=2.0, floor_area_m2=801), "A-5")


def test_a5_narrow_road_r2_limit_is_road_width_times_40_percent():
    # road 4 m -> FAR limit 1.6
    assert_ok(base(zone="R2", road_width_m=4.0, floor_area_m2=1600))
    assert_only(base(zone="R2", road_width_m=4.0, floor_area_m2=1601), "A-5")


def test_a5_narrow_road_c_limit_is_road_width_times_60_percent():
    # road 5 m -> FAR limit 3.0
    assert_ok(base(zone="C", road_width_m=5.0, floor_area_m2=3000))
    assert_only(base(zone="C", road_width_m=5.0, floor_area_m2=3001), "A-5")


def test_a5_does_not_loosen_article_4():
    # road 10 m in R2 gives an Article 5 limit of 4.0, but Article 4 still caps FAR at 2.0
    assert_only(base(zone="R2", road_width_m=10.0, floor_area_m2=2001), "A-4")


# Article 6: height limits


@pytest.mark.parametrize("height,ok", [(10.0, True), (10.1, False)])
def test_a6_r1_height_limit_is_10m(height, ok):
    app = base(zone="R1", height_m=height)
    if ok:
        assert_ok(app)
    else:
        assert_only(app, "A-6")


@pytest.mark.parametrize("height,ok", [(20.0, True), (20.5, False)])
def test_a6_r2_height_limit_is_20m(height, ok):
    app = base(zone="R2", height_m=height)
    if ok:
        assert_ok(app)
    else:
        assert_only(app, "A-6")


def test_a6_c_zone_has_no_height_limit():
    assert_ok(base(zone="C", height_m=100.0))


# Article 7: R1 setbacks of at least 1.0 m


def test_a7_r1_front_setback_at_least_1m():
    assert_ok(base(zone="R1", setback_front_m=1.0))
    assert_only(base(zone="R1", setback_front_m=0.99), "A-7")


def test_a7_r1_side_setback_at_least_1m():
    assert_ok(base(zone="R1", setback_side_m=1.0))
    assert_only(base(zone="R1", setback_side_m=0.5), "A-7")


def test_a7_both_setbacks_short_reports_article_once():
    assert_only(base(zone="R1", setback_front_m=0.5, setback_side_m=0.5), "A-7")


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_a7_setback_rule_applies_only_to_r1(zone):
    assert_ok(base(zone=zone, setback_front_m=0.5, setback_side_m=0.5))


# Article 8: parking for apartments with more than 10 dwelling units


@pytest.mark.parametrize(
    "units,parking,ok",
    [
        (11, 4, True),
        (11, 3, False),
        (12, 4, True),
        (13, 4, False),
        (13, 5, True),
        (15, 5, True),
        (16, 5, False),
        (10, 0, True),  # not more than 10 units: no parking requirement
        (9, 0, True),
    ],
)
def test_a8_apartment_parking_is_one_per_three_units_rounded_up(units, parking, ok):
    app = base(
        zone="R2",
        use="apartment",
        floor_area_m2=400,
        dwelling_units=units,
        parking_spaces=parking,
    )
    if ok:
        assert_ok(app)
    else:
        assert_only(app, "A-8")


def test_a8_houses_have_no_parking_requirement_here():
    assert_ok(base(zone="R2", use="house", dwelling_units=30, parking_spaces=0))


# Article 9: approval iff no violation of Articles 2 to 8


def test_a9_approved_only_when_nothing_is_violated():
    assert impl.review(base())["approved"] is True
    assert impl.review(base(footprint_m2=600, floor_area_m2=600))["approved"] is False


def test_a9_article_9_is_never_reported_as_violation():
    result = impl.review(base(height_m=50.0, setback_front_m=0.1))
    assert "A-9" not in result["violations"]


def test_multiple_violations_are_listed_in_article_order():
    app = base(zone="R1", corner_lot=True, footprint_m2=600, floor_area_m2=600, height_m=12.0)
    assert impl.review(app) == {"approved": False, "violations": ["A-2", "A-6"]}


def test_article_4_and_5_can_both_be_violated():
    app = base(zone="R1", road_width_m=2.0, floor_area_m2=1001)
    assert impl.review(app) == {"approved": False, "violations": ["A-4", "A-5"]}

import pytest

import impl


def base(**overrides):
    """An application far inside every limit. Tests change only what they examine."""
    app = {
        "zone": "R1",
        "lot_area_m2": 200,
        "footprint_m2": 60,      # 30%
        "floor_area_m2": 100,    # 50%
        "height_m": 6.0,
        "road_width_m": 15.0,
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
    assert impl.review(app) == {"approved": True, "violations": []}


def assert_only(app, *articles):
    res = impl.review(app)
    assert res["violations"] == list(articles)
    assert res["approved"] is False


def test_baseline_approved():
    for zone in ("R1", "R2", "C"):
        assert_ok(base(zone=zone))


# --- Article 2: coverage ---
@pytest.mark.parametrize("zone,ok_fp", [("R1", 100), ("R2", 120), ("C", 160)])
def test_coverage_limits(zone, ok_fp):
    assert_ok(base(zone=zone, footprint_m2=ok_fp))
    assert_only(base(zone=zone, footprint_m2=ok_fp + 1), "A-2")


# --- Article 3: corner lot adds 10 percentage points ---
@pytest.mark.parametrize("zone,ok_fp", [("R1", 120), ("R2", 140), ("C", 180)])
def test_corner_lot_limits(zone, ok_fp):
    assert_ok(base(zone=zone, corner_lot=True, footprint_m2=ok_fp))
    assert_only(base(zone=zone, corner_lot=True, footprint_m2=ok_fp + 1), "A-2")


def test_corner_is_percentage_points_not_multiplicative():
    # 57.5% coverage: allowed under 60% (points), would fail under 55% (x1.1)
    assert_ok(base(corner_lot=True, footprint_m2=115))
    assert_only(base(corner_lot=False, footprint_m2=115), "A-2")


# --- Article 4: floor area ratio ---
@pytest.mark.parametrize("zone,ok_fa", [("R1", 200), ("R2", 400), ("C", 800)])
def test_far_limits(zone, ok_fa):
    assert_ok(base(zone=zone, floor_area_m2=ok_fa))
    assert_only(base(zone=zone, floor_area_m2=ok_fa + 1), "A-4")


# --- Article 5: narrow front road ---
@pytest.mark.parametrize("zone,road,ok_fa", [
    ("R1", 2.0, 160),   # 2 * 40% = 80%
    ("R2", 4.0, 320),   # 4 * 40% = 160%
    ("C", 5.0, 600),    # 5 * 60% = 300%
    ("R2", 4.5, 360),   # 4.5 * 40% = 180%, fractional width
])
def test_road_far_limits(zone, road, ok_fa):
    assert_ok(base(zone=zone, road_width_m=road, floor_area_m2=ok_fa))
    assert_only(base(zone=zone, road_width_m=road, floor_area_m2=ok_fa + 1), "A-5")


@pytest.mark.parametrize("zone,fa", [("R1", 200), ("R2", 400), ("C", 800)])
def test_road_of_12m_or_more_does_not_apply(zone, fa):
    assert_ok(base(zone=zone, road_width_m=12.0, floor_area_m2=fa))
    assert_ok(base(zone=zone, road_width_m=30.0, floor_area_m2=fa))


def test_road_just_below_12m_applies():
    # R2, 11.9 m -> 476% limit. Article 4 (200%) still binds independently.
    assert_ok(base(zone="R2", road_width_m=11.9, floor_area_m2=400))
    assert_only(base(zone="R2", road_width_m=11.9, floor_area_m2=401), "A-4")


def test_articles_4_and_5_reported_together():
    # R1, road 2.5 m -> 100%, same as Article 4
    assert_ok(base(road_width_m=2.5, floor_area_m2=200))
    assert_only(base(road_width_m=2.5, floor_area_m2=201), "A-4", "A-5")


# --- Article 6: height ---
@pytest.mark.parametrize("zone,limit", [("R1", 10.0), ("R2", 20.0)])
def test_height_limits(zone, limit):
    assert_ok(base(zone=zone, height_m=limit))
    assert_only(base(zone=zone, height_m=limit + 0.01), "A-6")


def test_no_height_limit_in_commercial():
    assert_ok(base(zone="C", height_m=150.0))


# --- Article 7: R1 setbacks ---
def test_r1_setbacks():
    assert_ok(base(setback_front_m=1.0, setback_side_m=1.0))
    assert_only(base(setback_front_m=0.99), "A-7")
    assert_only(base(setback_side_m=0.99), "A-7")
    assert_only(base(setback_front_m=0.0, setback_side_m=0.0), "A-7")


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_setbacks_only_apply_in_r1(zone):
    assert_ok(base(zone=zone, setback_front_m=0.0, setback_side_m=0.0))


# --- Article 8: apartment parking ---
@pytest.mark.parametrize("units,required", [(11, 4), (12, 4), (13, 5), (30, 10), (31, 11)])
def test_apartment_parking(units, required):
    app = dict(zone="C", use="apartment", dwelling_units=units)
    assert_ok(base(parking_spaces=required, **app))
    assert_only(base(parking_spaces=required - 1, **app), "A-8")


def test_apartment_with_ten_or_fewer_units_needs_no_parking():
    assert_ok(base(zone="C", use="apartment", dwelling_units=10, parking_spaces=0))


@pytest.mark.parametrize("use", ["house", "shop", "office"])
def test_parking_only_for_apartments(use):
    assert_ok(base(zone="C", use=use, dwelling_units=20, parking_spaces=0))


# --- Article 9: approval iff no violations ---
def test_multiple_violations_listed_in_article_order():
    app = base(
        footprint_m2=150,       # A-2
        floor_area_m2=300,      # A-4
        road_width_m=3.0,       # A-5 (120%)
        height_m=12.0,          # A-6
        setback_side_m=0.5,     # A-7
        use="apartment", dwelling_units=12, parking_spaces=0,  # A-8
    )
    assert_only(app, "A-2", "A-4", "A-5", "A-6", "A-7", "A-8")


def test_result_shape():
    res = impl.review(base())
    assert set(res) == {"approved", "violations"}
    assert isinstance(res["approved"], bool)
    assert isinstance(res["violations"], list)

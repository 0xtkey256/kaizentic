import pytest

import impl


def make_app(**overrides):
    """An application far inside every limit in every zone."""
    app = {
        "zone": "R2",
        "lot_area_m2": 1000,
        "footprint_m2": 200,
        "floor_area_m2": 400,
        "height_m": 6.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 3.0,
        "setback_side_m": 3.0,
        "use": "house",
        "dwelling_units": 1,
        "parking_spaces": 2,
    }
    app.update(overrides)
    return app


def violations(**overrides):
    return impl.review(make_app(**overrides))["violations"]


# ---------- baseline / result shape ----------

@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_safe_application_is_approved(zone):
    result = impl.review(make_app(zone=zone))
    assert result == {"approved": True, "violations": []}


def test_result_shape():
    result = impl.review(make_app())
    assert set(result.keys()) == {"approved", "violations"}
    assert isinstance(result["approved"], bool)
    assert isinstance(result["violations"], list)


def test_review_does_not_mutate_input():
    app = make_app(zone="R1", footprint_m2=900, floor_area_m2=900)
    snapshot = dict(app)
    impl.review(app)
    assert app == snapshot


# ---------- Article 2: coverage ----------

@pytest.mark.parametrize("zone,limit", [("R1", 500), ("R2", 600), ("C", 800)])
def test_a2_coverage_at_limit_ok(zone, limit):
    assert violations(zone=zone, footprint_m2=limit, floor_area_m2=limit) == []


@pytest.mark.parametrize("zone,limit", [("R1", 500), ("R2", 600), ("C", 800)])
def test_a2_coverage_over_limit_violates(zone, limit):
    v = violations(zone=zone, footprint_m2=limit + 1, floor_area_m2=limit + 1)
    assert v == ["A-2"]


def test_a2_coverage_scales_with_lot_area():
    assert violations(zone="R1", lot_area_m2=300, footprint_m2=150, floor_area_m2=150) == []
    assert violations(zone="R1", lot_area_m2=300, footprint_m2=151, floor_area_m2=151) == ["A-2"]


# ---------- Article 3: corner lot bonus ----------

@pytest.mark.parametrize("zone,limit", [("R1", 600), ("R2", 700), ("C", 900)])
def test_a3_corner_lot_raises_limit_by_ten_points(zone, limit):
    assert violations(zone=zone, corner_lot=True,
                      footprint_m2=limit, floor_area_m2=limit) == []


@pytest.mark.parametrize("zone,limit", [("R1", 600), ("R2", 700), ("C", 900)])
def test_a3_corner_lot_over_raised_limit_violates(zone, limit):
    v = violations(zone=zone, corner_lot=True,
                   footprint_m2=limit + 1, floor_area_m2=limit + 1)
    assert v == ["A-2"]


def test_a3_bonus_only_for_corner_lots():
    assert violations(zone="R1", corner_lot=False,
                      footprint_m2=550, floor_area_m2=550) == ["A-2"]
    assert violations(zone="R1", corner_lot=True,
                      footprint_m2=550, floor_area_m2=550) == []


# ---------- Article 4: floor area ratio ----------

@pytest.mark.parametrize("zone,limit", [("R1", 1000), ("R2", 2000), ("C", 4000)])
def test_a4_far_at_limit_ok(zone, limit):
    assert violations(zone=zone, floor_area_m2=limit) == []


@pytest.mark.parametrize("zone,limit", [("R1", 1000), ("R2", 2000), ("C", 4000)])
def test_a4_far_over_limit_violates(zone, limit):
    assert violations(zone=zone, floor_area_m2=limit + 1) == ["A-4"]


def test_a4_far_scales_with_lot_area():
    assert violations(zone="R2", lot_area_m2=250, footprint_m2=50, floor_area_m2=500) == []
    assert violations(zone="R2", lot_area_m2=250, footprint_m2=50, floor_area_m2=501) == ["A-4"]


# ---------- Article 5: narrow front road ----------

@pytest.mark.parametrize("zone,road,limit", [
    ("R1", 2.0, 800),    # 2 m * 40% = 80%
    ("R2", 4.0, 1600),   # 4 m * 40% = 160%
    ("C", 5.0, 3000),    # 5 m * 60% = 300%
])
def test_a5_narrow_road_at_limit_ok(zone, road, limit):
    assert violations(zone=zone, road_width_m=road, floor_area_m2=limit) == []


@pytest.mark.parametrize("zone,road,limit", [
    ("R1", 2.0, 800),
    ("R2", 4.0, 1600),
    ("C", 5.0, 3000),
])
def test_a5_narrow_road_over_limit_violates(zone, road, limit):
    assert violations(zone=zone, road_width_m=road, floor_area_m2=limit + 1) == ["A-5"]


def test_a5_does_not_apply_on_wide_road():
    assert violations(zone="R2", road_width_m=12.0, floor_area_m2=2000) == []
    assert violations(zone="R2", road_width_m=30.0, floor_area_m2=1601) == []


def test_a5_uses_commercial_factor_in_c():
    # 5 m road: 40% factor would give 200%, the C factor gives 300%.
    assert violations(zone="C", road_width_m=5.0, floor_area_m2=2500) == []


def test_a5_fractional_road_width():
    # 4.5 m * 40% = 180%
    assert violations(zone="R2", road_width_m=4.5, floor_area_m2=1800) == []
    assert violations(zone="R2", road_width_m=4.5, floor_area_m2=1801) == ["A-5"]


def test_a4_and_a5_can_both_be_violated():
    assert violations(zone="R2", road_width_m=4.0, floor_area_m2=2001) == ["A-4", "A-5"]


def test_a4_only_when_road_limit_is_looser():
    # R1, 4 m road: road limit 160%, zone limit 100%.
    assert violations(zone="R1", road_width_m=4.0, floor_area_m2=1200) == ["A-4"]


# ---------- Article 6: height ----------

@pytest.mark.parametrize("zone,limit", [("R1", 10.0), ("R2", 20.0)])
def test_a6_height_at_limit_ok(zone, limit):
    assert violations(zone=zone, height_m=limit) == []


@pytest.mark.parametrize("zone,limit", [("R1", 10.0), ("R2", 20.0)])
def test_a6_height_over_limit_violates(zone, limit):
    assert violations(zone=zone, height_m=limit + 0.5) == ["A-6"]


def test_a6_r2_allows_more_than_r1():
    assert violations(zone="R2", height_m=15.0) == []
    assert violations(zone="R1", height_m=15.0) == ["A-6"]


def test_a6_no_height_limit_in_c():
    assert violations(zone="C", height_m=150.0) == []


# ---------- Article 7: setbacks ----------

def test_a7_setbacks_at_minimum_ok():
    assert violations(zone="R1", setback_front_m=1.0, setback_side_m=1.0) == []


def test_a7_front_setback_too_small():
    assert violations(zone="R1", setback_front_m=0.9) == ["A-7"]


def test_a7_side_setback_too_small():
    assert violations(zone="R1", setback_side_m=0.9) == ["A-7"]


def test_a7_both_too_small_reported_once():
    assert violations(zone="R1", setback_front_m=0.0, setback_side_m=0.5) == ["A-7"]


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_a7_only_applies_in_r1(zone):
    assert violations(zone=zone, setback_front_m=0.0, setback_side_m=0.0) == []


# ---------- Article 8: parking ----------

@pytest.mark.parametrize("units,required", [
    (11, 4), (12, 4), (13, 5), (15, 5), (16, 6), (30, 10), (31, 11),
])
def test_a8_required_parking_rounded_up(units, required):
    assert violations(use="apartment", dwelling_units=units,
                      parking_spaces=required) == []
    assert violations(use="apartment", dwelling_units=units,
                      parking_spaces=required - 1) == ["A-8"]


def test_a8_extra_parking_ok():
    assert violations(use="apartment", dwelling_units=12, parking_spaces=50) == []


def test_a8_ten_units_or_fewer_exempt():
    assert violations(use="apartment", dwelling_units=10, parking_spaces=0) == []
    assert violations(use="apartment", dwelling_units=3, parking_spaces=0) == []


@pytest.mark.parametrize("use", ["house", "shop", "office"])
def test_a8_only_applies_to_apartments(use):
    assert violations(use=use, dwelling_units=30, parking_spaces=0) == []


@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_a8_applies_in_every_zone(zone):
    assert violations(zone=zone, use="apartment",
                      dwelling_units=20, parking_spaces=6) == ["A-8"]


# ---------- Article 9: approval ----------

def test_a9_single_violation_rejects():
    result = impl.review(make_app(zone="R1", height_m=11.0))
    assert result["approved"] is False
    assert result["violations"] == ["A-6"]


def test_a9_all_violations_reported():
    result = impl.review(make_app(
        zone="R1",
        footprint_m2=900,
        floor_area_m2=1800,      # FAR 180% > 100% and > 4 m * 40% = 160%
        road_width_m=4.0,
        height_m=12.0,
        setback_front_m=0.5,
        use="apartment",
        dwelling_units=12,
        parking_spaces=1,
    ))
    assert result["approved"] is False
    assert sorted(result["violations"]) == ["A-2", "A-4", "A-5", "A-6", "A-7", "A-8"]


def test_a9_no_duplicate_violations():
    v = violations(zone="R1", footprint_m2=900, floor_area_m2=1800,
                   road_width_m=4.0, height_m=12.0,
                   setback_front_m=0.5, setback_side_m=0.5)
    assert len(v) == len(set(v))


@pytest.mark.parametrize("overrides", [
    {},
    {"zone": "R1", "footprint_m2": 501, "floor_area_m2": 501},
    {"zone": "C", "floor_area_m2": 4001},
    {"zone": "R2", "height_m": 25.0},
    {"use": "apartment", "dwelling_units": 11, "parking_spaces": 0},
])
def test_a9_approved_iff_no_violations(overrides):
    result = impl.review(make_app(**overrides))
    assert result["approved"] == (len(result["violations"]) == 0)

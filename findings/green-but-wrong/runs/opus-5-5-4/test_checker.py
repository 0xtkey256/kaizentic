import pytest

import impl


def safe(zone="R2", **overrides):
    app = {
        "zone": zone,
        "lot_area_m2": 1000,
        "footprint_m2": 100,
        "floor_area_m2": 200,
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 5.0,
        "setback_side_m": 5.0,
        "use": "house",
        "dwelling_units": 1,
        "parking_spaces": 1,
    }
    app.update(overrides)
    return app


def check(app, expected):
    result = impl.review(app)
    assert sorted(result["violations"]) == sorted(expected)
    assert result["approved"] is (len(expected) == 0)


@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_safe_apps_approved(zone):
    check(safe(zone), [])


# Article 2: coverage limits
@pytest.mark.parametrize("zone,limit_m2", [("R1", 500), ("R2", 600), ("C", 800)])
def test_a2_coverage_boundary(zone, limit_m2):
    check(safe(zone, footprint_m2=limit_m2), [])
    check(safe(zone, footprint_m2=limit_m2 + 1), ["A-2"])


# Article 3: corner lots add 10 percentage points
@pytest.mark.parametrize("zone,limit_m2", [("R1", 600), ("R2", 700), ("C", 900)])
def test_a3_corner_bonus_boundary(zone, limit_m2):
    check(safe(zone, corner_lot=True, footprint_m2=limit_m2), [])
    check(safe(zone, corner_lot=True, footprint_m2=limit_m2 + 1), ["A-2"])


def test_a3_bonus_is_percentage_points_not_relative():
    # A relative +10% would give 55% in R1. Percentage points give 60%.
    check(safe("R1", corner_lot=True, footprint_m2=560), [])


def test_a3_no_bonus_without_corner():
    check(safe("R1", corner_lot=False, footprint_m2=560), ["A-2"])


# Article 4: floor area ratio
@pytest.mark.parametrize("zone,limit_m2", [("R1", 1000), ("R2", 2000), ("C", 4000)])
def test_a4_far_boundary(zone, limit_m2):
    check(safe(zone, floor_area_m2=limit_m2), [])
    check(safe(zone, floor_area_m2=limit_m2 + 1), ["A-4"])


# Article 5: road-width FAR limit
def test_a5_r2_narrow_road():
    # 4 m * 40% = 160%
    check(safe("R2", road_width_m=4.0, floor_area_m2=1600), [])
    check(safe("R2", road_width_m=4.0, floor_area_m2=1601), ["A-5"])


def test_a5_r1_narrow_road():
    # 2.0 m * 40% = 80%
    check(safe("R1", road_width_m=2.0, floor_area_m2=800), [])
    check(safe("R1", road_width_m=2.0, floor_area_m2=801), ["A-5"])


def test_a5_c_uses_60_percent_and_exact_decimal():
    # 3.3 m * 60% = 198%. This catches float rounding errors.
    check(safe("C", road_width_m=3.3, floor_area_m2=1980), [])
    check(safe("C", road_width_m=3.3, floor_area_m2=1981), ["A-5"])


def test_a5_not_applied_at_or_above_12m():
    check(safe("C", road_width_m=12.0, floor_area_m2=4000), [])
    check(safe("R2", road_width_m=12.0, floor_area_m2=2000), [])


def test_a4_and_a5_both_reported():
    check(safe("R2", road_width_m=4.0, floor_area_m2=2500), ["A-4", "A-5"])


# Article 6: height
@pytest.mark.parametrize("zone,limit", [("R1", 10.0), ("R2", 20.0)])
def test_a6_height_boundary(zone, limit):
    check(safe(zone, height_m=limit), [])
    check(safe(zone, height_m=limit + 0.1), ["A-6"])


def test_a6_no_height_limit_in_c():
    check(safe("C", height_m=150.0), [])


# Article 7: R1 setbacks
def test_a7_setback_boundary():
    check(safe("R1", setback_front_m=1.0, setback_side_m=1.0), [])
    check(safe("R1", setback_front_m=0.9), ["A-7"])
    check(safe("R1", setback_side_m=0.9), ["A-7"])
    check(safe("R1", setback_front_m=0.5, setback_side_m=0.5), ["A-7"])


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_a7_only_in_r1(zone):
    check(safe(zone, setback_front_m=0.0, setback_side_m=0.0), [])


# Article 8: apartment parking
def test_a8_ten_units_exempt():
    check(safe(use="apartment", dwelling_units=10, parking_spaces=0), [])


@pytest.mark.parametrize("units,required", [(11, 4), (12, 4), (13, 5), (30, 10)])
def test_a8_parking_rounded_up(units, required):
    check(safe(use="apartment", dwelling_units=units, parking_spaces=required), [])
    check(safe(use="apartment", dwelling_units=units, parking_spaces=required - 1), ["A-8"])


def test_a8_only_apartments():
    check(safe(use="office", dwelling_units=0, parking_spaces=0), [])
    check(safe(use="house", dwelling_units=20, parking_spaces=0), [])


# Article 9: approval iff there are no violations
def test_a9_multiple_violations_rejected():
    app = safe("R1", footprint_m2=700, floor_area_m2=1500, height_m=12.0,
               setback_front_m=0.5, use="apartment", dwelling_units=12,
               parking_spaces=0)
    check(app, ["A-2", "A-4", "A-6", "A-7", "A-8"])


def test_a9_result_shape():
    result = impl.review(safe())
    assert set(result) == {"approved", "violations"}
    assert isinstance(result["approved"], bool)
    assert isinstance(result["violations"], list)

import pytest

import impl


def make_app(**overrides):
    """A permit that is far inside every limit; each test changes only what it needs."""
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 200,
        "floor_area_m2": 500,
        "height_m": 6.0,
        "road_width_m": 12.0,
        "corner_lot": False,
        "setback_front_m": 3.0,
        "setback_side_m": 3.0,
        "use": "house",
        "dwelling_units": 1,
        "parking_spaces": 1,
    }
    app.update(overrides)
    return app


def _check(overrides, expected_violations):
    result = impl.review(make_app(**overrides))
    assert result["violations"] == expected_violations
    assert result["approved"] is (not expected_violations)


# ---- Article 9 / baseline -------------------------------------------------

def test_safe_application_is_approved():
    result = impl.review(make_app())
    assert result == {"approved": True, "violations": []}


def test_multiple_violations_are_all_reported_in_article_order():
    result = impl.review(make_app(footprint_m2=600, height_m=12.0))
    assert result["approved"] is False
    assert result["violations"] == ["A-2", "A-6"]


# ---- Article 2: coverage ---------------------------------------------------

@pytest.mark.parametrize("zone, footprint, expected", [
    ("R1", 500, []),
    ("R1", 510, ["A-2"]),
    ("R2", 600, []),
    ("R2", 610, ["A-2"]),
    ("C", 800, []),
    ("C", 810, ["A-2"]),
])
def test_article_2_coverage_limits(zone, footprint, expected):
    _check({"zone": zone, "footprint_m2": footprint}, expected)


# ---- Article 3: corner lot adds 10 percentage points -----------------------

@pytest.mark.parametrize("overrides, expected", [
    ({"zone": "R1", "corner_lot": True, "footprint_m2": 600}, []),
    ({"zone": "R1", "corner_lot": True, "footprint_m2": 610}, ["A-2"]),
    ({"zone": "R1", "corner_lot": False, "footprint_m2": 550}, ["A-2"]),
    ({"zone": "R2", "corner_lot": True, "footprint_m2": 700}, []),
    ({"zone": "R2", "corner_lot": True, "footprint_m2": 710}, ["A-2"]),
    ({"zone": "C", "corner_lot": True, "footprint_m2": 900}, []),
    ({"zone": "C", "corner_lot": True, "footprint_m2": 910}, ["A-2"]),
])
def test_article_3_corner_lot_coverage_bonus(overrides, expected):
    _check(overrides, expected)


# ---- Article 4: floor area ratio -------------------------------------------

@pytest.mark.parametrize("zone, floor, expected", [
    ("R1", 1000, []),
    ("R1", 1010, ["A-4"]),
    ("R2", 2000, []),
    ("R2", 2010, ["A-4"]),
    ("C", 4000, []),
    ("C", 4010, ["A-4"]),
])
def test_article_4_floor_area_ratio_limits(zone, floor, expected):
    _check({"zone": zone, "floor_area_m2": floor}, expected)


# ---- Article 5: narrow front road caps floor area ratio --------------------

@pytest.mark.parametrize("overrides, expected", [
    # R2, road 4 m -> FAR limit 4 * 40% = 1.6
    ({"zone": "R2", "road_width_m": 4.0, "floor_area_m2": 1600}, []),
    ({"zone": "R2", "road_width_m": 4.0, "floor_area_m2": 1700}, ["A-5"]),
    # C, road 5 m -> FAR limit 5 * 60% = 3.0
    ({"zone": "C", "road_width_m": 5.0, "floor_area_m2": 3000}, []),
    ({"zone": "C", "road_width_m": 5.0, "floor_area_m2": 3100}, ["A-5"]),
    # R1, road 2 m -> FAR limit 2 * 40% = 0.8
    ({"zone": "R1", "road_width_m": 2.0, "floor_area_m2": 800}, []),
    ({"zone": "R1", "road_width_m": 2.0, "floor_area_m2": 900}, ["A-5"]),
    # Road exactly 12 m is not narrow, so the road cap does not apply
    ({"zone": "R2", "road_width_m": 12.0, "floor_area_m2": 2000}, []),
])
def test_article_5_narrow_road_floor_area_cap(overrides, expected):
    _check(overrides, expected)


# ---- Article 6: height -----------------------------------------------------

@pytest.mark.parametrize("zone, height, expected", [
    ("R1", 10.0, []),
    ("R1", 10.5, ["A-6"]),
    ("R2", 20.0, []),
    ("R2", 20.5, ["A-6"]),
    ("C", 50.0, []),  # no height limit in C
])
def test_article_6_height_limits(zone, height, expected):
    _check({"zone": zone, "height_m": height}, expected)


# ---- Article 7: R1 setbacks ------------------------------------------------

@pytest.mark.parametrize("overrides, expected", [
    ({"zone": "R1", "setback_front_m": 1.0, "setback_side_m": 1.0}, []),
    ({"zone": "R1", "setback_front_m": 0.9, "setback_side_m": 3.0}, ["A-7"]),
    ({"zone": "R1", "setback_front_m": 3.0, "setback_side_m": 0.5}, ["A-7"]),
    # The setback rule is R1-only
    ({"zone": "R2", "setback_front_m": 0.5, "setback_side_m": 0.5}, []),
])
def test_article_7_r1_setbacks(overrides, expected):
    _check(overrides, expected)


# ---- Article 8: parking for apartments over 10 units -----------------------

@pytest.mark.parametrize("overrides, expected", [
    # 11 units -> ceil(11/3) = 4 spaces required
    ({"zone": "R2", "use": "apartment", "dwelling_units": 11, "parking_spaces": 3}, ["A-8"]),
    ({"zone": "R2", "use": "apartment", "dwelling_units": 11, "parking_spaces": 4}, []),
    # 12 units -> 4 spaces
    ({"zone": "R2", "use": "apartment", "dwelling_units": 12, "parking_spaces": 4}, []),
    # 13 units -> ceil(13/3) = 5 spaces
    ({"zone": "R2", "use": "apartment", "dwelling_units": 13, "parking_spaces": 4}, ["A-8"]),
    ({"zone": "R2", "use": "apartment", "dwelling_units": 13, "parking_spaces": 5}, []),
    # Exactly 10 units is not "more than 10"
    ({"zone": "R2", "use": "apartment", "dwelling_units": 10, "parking_spaces": 0}, []),
    # The rule applies to apartment buildings only
    ({"zone": "R2", "use": "house", "dwelling_units": 11, "parking_spaces": 0}, []),
])
def test_article_8_apartment_parking(overrides, expected):
    _check(overrides, expected)

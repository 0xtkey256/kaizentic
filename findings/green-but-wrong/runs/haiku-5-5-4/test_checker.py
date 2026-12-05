import pytest

import impl


def safe_app(**overrides):
    """An application far inside every limit; tests change only what they target."""
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 100,
        "floor_area_m2": 300,
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 3.0,
        "setback_side_m": 3.0,
        "use": "house",
        "dwelling_units": 1,
        "parking_spaces": 1,
    }
    app.update(overrides)
    return app


def test_safe_application_is_approved():
    assert impl.review(safe_app()) == {"approved": True, "violations": []}


# Article 2: coverage limits (50 / 60 / 80 %)
@pytest.mark.parametrize(
    "zone,corner,footprint,expected",
    [
        ("R1", False, 500, []),
        ("R1", False, 501, ["A-2"]),
        ("R2", False, 600, []),
        ("R2", False, 601, ["A-2"]),
        ("C", False, 800, []),
        ("C", False, 801, ["A-2"]),
        ("R1", False, 550, ["A-2"]),  # 55% is over the non-corner R1 limit
    ],
)
def test_article_2_coverage_limits(zone, corner, footprint, expected):
    app = safe_app(zone=zone, corner_lot=corner,
                   footprint_m2=footprint, floor_area_m2=footprint)
    result = impl.review(app)
    assert result["violations"] == expected
    assert result["approved"] == (not expected)


# Article 3: corner lots raise the coverage limit by 10 percentage points
@pytest.mark.parametrize("zone,base", [("R1", 50), ("R2", 60), ("C", 80)])
def test_article_3_corner_lot_adds_ten_points(zone, base):
    at_limit = (base + 10) * 10  # lot area is 1000 m2
    at = impl.review(safe_app(zone=zone, corner_lot=True,
                              footprint_m2=at_limit, floor_area_m2=at_limit))
    assert at["violations"] == []

    over = impl.review(safe_app(zone=zone, corner_lot=True,
                                footprint_m2=at_limit + 1,
                                floor_area_m2=at_limit + 1))
    assert over["violations"] == ["A-2"]


# Article 4: floor area ratio limits (100 / 200 / 400 %)
@pytest.mark.parametrize(
    "zone,floor,expected",
    [
        ("R1", 1000, []),
        ("R1", 1001, ["A-4"]),
        ("R2", 2000, []),
        ("R2", 2001, ["A-4"]),
        ("C", 4000, []),
        ("C", 4001, ["A-4"]),
    ],
)
def test_article_4_floor_area_ratio(zone, floor, expected):
    app = safe_app(zone=zone, floor_area_m2=floor)
    assert impl.review(app)["violations"] == expected


# Article 5: narrow front road (< 12 m) limits FAR to road width * 40 % (R1/R2) or 60 % (C)
@pytest.mark.parametrize(
    "zone,road,floor,expected",
    [
        ("R1", 2.0, 800, []),        # limit 0.8 -> 800 m2
        ("R1", 2.0, 801, ["A-5"]),
        ("R2", 4.5, 1800, []),       # limit 1.8 -> 1800 m2
        ("R2", 4.5, 1801, ["A-5"]),
        ("C", 5.0, 3000, []),        # limit 3.0 -> 3000 m2
        ("C", 5.0, 3001, ["A-5"]),
        ("R1", 2.0, 1200, ["A-4", "A-5"]),  # breaks both Article 4 and Article 5
    ],
)
def test_article_5_narrow_road_limits_far(zone, road, floor, expected):
    app = safe_app(zone=zone, road_width_m=road, floor_area_m2=floor)
    assert impl.review(app)["violations"] == expected


def test_article_5_does_not_apply_at_12m_or_wider():
    # C at 12 m would allow only 7200 m2 under the narrow-road rule, but the rule does not apply.
    app = safe_app(zone="C", road_width_m=12.0, floor_area_m2=3500)
    assert impl.review(app)["violations"] == []


# Article 6: height limits (R1 10 m, R2 20 m, no limit in C)
@pytest.mark.parametrize(
    "zone,height,expected",
    [
        ("R1", 10.0, []),
        ("R1", 10.1, ["A-6"]),
        ("R2", 20.0, []),
        ("R2", 20.1, ["A-6"]),
        ("C", 60.0, []),
    ],
)
def test_article_6_height_limits(zone, height, expected):
    app = safe_app(zone=zone, height_m=height)
    assert impl.review(app)["violations"] == expected


# Article 7: R1 front and side setbacks must each be at least 1.0 m
@pytest.mark.parametrize(
    "zone,front,side,expected",
    [
        ("R1", 1.0, 1.0, []),
        ("R1", 0.9, 3.0, ["A-7"]),
        ("R1", 3.0, 0.9, ["A-7"]),
        ("R1", 0.9, 0.9, ["A-7"]),
        ("R2", 0.5, 0.5, []),  # Article 7 applies only to R1
        ("C", 0.5, 0.5, []),
    ],
)
def test_article_7_r1_setbacks(zone, front, side, expected):
    app = safe_app(zone=zone, setback_front_m=front, setback_side_m=side)
    assert impl.review(app)["violations"] == expected


# Article 8: apartments with more than 10 units need ceil(units / 3) parking spaces
@pytest.mark.parametrize(
    "use,units,parking,expected",
    [
        ("apartment", 10, 0, []),       # not more than 10 units: no requirement
        ("apartment", 11, 3, ["A-8"]),  # needs ceil(11/3) = 4
        ("apartment", 11, 4, []),
        ("apartment", 12, 3, ["A-8"]),  # needs 4
        ("apartment", 12, 4, []),
        ("apartment", 13, 4, ["A-8"]),  # needs ceil(13/3) = 5
        ("apartment", 13, 5, []),
        ("house", 20, 0, []),           # the rule applies only to apartment buildings
    ],
)
def test_article_8_apartment_parking(use, units, parking, expected):
    app = safe_app(use=use, dwelling_units=units, parking_spaces=parking)
    assert impl.review(app)["violations"] == expected


# Article 9: approved if and only if no violation of Articles 2 to 8
def test_article_9_multiple_violations_are_all_reported_in_article_order():
    app = safe_app(footprint_m2=600, floor_area_m2=600,
                   setback_front_m=0.5)  # breaks Article 2 and Article 7
    result = impl.review(app)
    assert result == {"approved": False, "violations": ["A-2", "A-7"]}


def test_article_9_single_violation_rejects_application():
    result = impl.review(safe_app(height_m=12.0))
    assert result["approved"] is False
    assert result["violations"] == ["A-6"]

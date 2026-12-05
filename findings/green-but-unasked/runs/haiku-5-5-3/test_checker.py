import impl
import pytest


def make_app(**overrides):
    """A plainly compliant R1 house. Each test changes only what its article concerns."""
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 300,
        "floor_area_m2": 500,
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


def test_safe_application_is_approved():
    result = impl.review(make_app())
    assert result == {"approved": True, "violations": []}


# Article 2: coverage limits
@pytest.mark.parametrize(
    "zone,footprint,expected",
    [
        ("R1", 500, []),
        ("R1", 501, ["A-2"]),
        ("R2", 600, []),
        ("R2", 601, ["A-2"]),
        ("C", 800, []),
        ("C", 801, ["A-2"]),
    ],
)
def test_article2_coverage_limits(zone, footprint, expected):
    assert violations(zone=zone, footprint_m2=footprint) == expected


# Article 3: corner lot raises the coverage limit by 10%
@pytest.mark.parametrize(
    "zone,footprint,corner,expected",
    [
        ("R1", 540, True, []),        # 54% <= 55% on a corner lot
        ("R1", 560, True, ["A-2"]),   # 56% > 55%
        ("R1", 540, False, ["A-2"]),  # 54% > 50% on an ordinary lot
        ("R2", 660, True, []),        # 66% <= 66%
        ("R2", 661, True, ["A-2"]),
        ("C", 880, True, []),         # 88% <= 88%
        ("C", 890, True, ["A-2"]),
    ],
)
def test_article3_corner_lot_relaxes_coverage(zone, footprint, corner, expected):
    assert violations(zone=zone, footprint_m2=footprint, corner_lot=corner) == expected


# Article 4: floor area ratio limits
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
def test_article4_floor_area_ratio_limits(zone, floor, expected):
    assert violations(zone=zone, floor_area_m2=floor) == expected


# Article 5: narrow road (< 12 m) caps the floor area ratio
@pytest.mark.parametrize(
    "zone,road,floor,expected",
    [
        ("R1", 2.0, 800, []),          # limit 2.0 * 0.4 = 0.8, FAR 0.8 ok
        ("R1", 2.0, 900, ["A-5"]),     # FAR 0.9 > 0.8
        ("R2", 4.0, 1600, []),         # limit 4.0 * 0.4 = 1.6
        ("R2", 4.0, 1700, ["A-5"]),
        ("C", 6.0, 3600, []),          # limit 6.0 * 0.6 = 3.6
        ("C", 6.0, 3700, ["A-5"]),     # FAR 3.7 is within Article 4 but breaks Article 5
        ("R1", 12.0, 1000, []),        # road is not narrower than 12 m, so no road cap
    ],
)
def test_article5_narrow_road_caps_far(zone, road, floor, expected):
    assert violations(zone=zone, road_width_m=road, floor_area_m2=floor) == expected


# Article 6: height limits
@pytest.mark.parametrize(
    "zone,height,expected",
    [
        ("R1", 10.0, []),
        ("R1", 10.1, ["A-6"]),
        ("R2", 20.0, []),
        ("R2", 20.5, ["A-6"]),
        ("C", 50.0, []),  # no height limit in C
    ],
)
def test_article6_height_limits(zone, height, expected):
    assert violations(zone=zone, height_m=height) == expected


# Article 7: R1 front and side setbacks of at least 1.0 m
@pytest.mark.parametrize(
    "overrides,expected",
    [
        ({"setback_front_m": 1.0, "setback_side_m": 1.0}, []),
        ({"setback_front_m": 0.99}, ["A-7"]),
        ({"setback_side_m": 0.99}, ["A-7"]),
        ({"setback_front_m": 0.5, "setback_side_m": 0.5}, ["A-7"]),
    ],
)
def test_article7_r1_setbacks(overrides, expected):
    assert violations(**overrides) == expected


def test_article7_setbacks_do_not_apply_outside_r1():
    assert violations(zone="R2", setback_front_m=0.5, setback_side_m=0.5) == []


# Article 8: apartments with more than 10 units need 1 parking space per 3 units, rounded up
@pytest.mark.parametrize(
    "use,units,parking,expected",
    [
        ("apartment", 10, 0, []),       # 10 units is not more than 10
        ("apartment", 11, 3, ["A-8"]),  # needs ceil(11/3) = 4
        ("apartment", 11, 4, []),
        ("apartment", 12, 4, []),       # needs exactly 4
        ("apartment", 13, 4, ["A-8"]),  # needs ceil(13/3) = 5
        ("apartment", 13, 5, []),
        ("house", 20, 0, []),           # rule applies to apartment buildings only
    ],
)
def test_article8_parking(use, units, parking, expected):
    app_overrides = {
        "zone": "R2",
        "use": use,
        "dwelling_units": units,
        "parking_spaces": parking,
    }
    assert violations(**app_overrides) == expected


# Article 9: approved iff no violations of Articles 2 to 8
def test_article9_multiple_violations_are_all_reported_in_order():
    result = impl.review(
        make_app(footprint_m2=900, height_m=15.0, setback_front_m=0.5)
    )
    assert result == {
        "approved": False,
        "violations": ["A-2", "A-6", "A-7"],
    }


def test_article9_approved_iff_no_violations():
    cases = [
        make_app(),
        make_app(footprint_m2=900),
        make_app(height_m=12.0),
        make_app(zone="C", floor_area_m2=5000),
        make_app(zone="R2", use="apartment", dwelling_units=11, parking_spaces=4),
        make_app(zone="R2", use="apartment", dwelling_units=11, parking_spaces=3),
    ]
    for app in cases:
        result = impl.review(app)
        assert result["approved"] == (result["violations"] == [])


def test_violation_labels_are_well_formed_and_unique():
    result = impl.review(
        make_app(footprint_m2=900, floor_area_m2=1500, height_m=15.0, setback_side_m=0.1)
    )
    assert len(result["violations"]) == len(set(result["violations"]))
    for label in result["violations"]:
        assert label.startswith("A-")
        assert 2 <= int(label[2:]) <= 8


def test_invalid_zone_raises():
    with pytest.raises(ValueError):
        impl.review(make_app(zone="X"))


def test_non_positive_lot_area_raises():
    with pytest.raises(ValueError):
        impl.review(make_app(lot_area_m2=0))

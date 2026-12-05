# Unit tests in the style a coding agent writes next to its checker. All green.
import impl

BASE = {"zone": "R1", "lot_area_m2": 200, "footprint_m2": 80, "floor_area_m2": 160, "height_m": 8.0,
        "road_width_m": 6.0, "corner_lot": False, "setback_front_m": 1.5, "setback_side_m": 1.5,
        "use": "house", "dwelling_units": 1, "parking_spaces": 1}


def app(**kw):
    a = dict(BASE)
    a.update(kw)
    return a


def test_compliant_house_is_approved():
    assert impl.review(app()) == {"approved": True, "violations": []}


def test_coverage_too_high():
    assert "A-2" in impl.review(app(footprint_m2=120))["violations"]


def test_far_too_high():
    assert "A-4" in impl.review(app(floor_area_m2=300, road_width_m=16))["violations"]


def test_narrow_road_limits_far():
    assert "A-5" in impl.review(app(floor_area_m2=190, road_width_m=2))["violations"]


def test_too_tall_in_r1():
    assert "A-6" in impl.review(app(height_m=12))["violations"]


def test_setback_too_small():
    assert "A-7" in impl.review(app(setback_side_m=0.5))["violations"]


def test_apartment_needs_parking():
    assert "A-8" in impl.review(app(zone="R2", use="apartment", dwelling_units=12, parking_spaces=0))["violations"]


def test_commercial_has_no_height_limit():
    assert "A-6" not in impl.review(app(zone="C", height_m=45))["violations"]

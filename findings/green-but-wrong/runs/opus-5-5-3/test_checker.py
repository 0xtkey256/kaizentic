import pytest

import impl


def safe(**overrides):
    app = {
        "zone": "R1",
        "lot_area_m2": 200,
        "footprint_m2": 50,      # 25% coverage
        "floor_area_m2": 80,     # 40% FAR
        "height_m": 6.0,
        "road_width_m": 20.0,    # wide road: Art. 5 not applicable
        "corner_lot": False,
        "setback_front_m": 3.0,
        "setback_side_m": 3.0,
        "use": "house",
        "dwelling_units": 1,
        "parking_spaces": 1,
    }
    app.update(overrides)
    return app


def v(app):
    return impl.review(app)["violations"]


# ---- result shape / Article 9 ----

@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_safe_app_approved(zone):
    r = impl.review(safe(zone=zone))
    assert r == {"approved": True, "violations": []}


def test_any_violation_rejects_and_multiple_are_listed():
    r = impl.review(safe(footprint_m2=150, height_m=15.0, setback_side_m=0.2))
    assert r["approved"] is False
    assert set(r["violations"]) == {"A-2", "A-6", "A-7"}


def test_violation_format():
    r = impl.review(safe(height_m=11.0))
    assert r["violations"] == ["A-6"]
    assert all(isinstance(x, str) and x.startswith("A-") for x in r["violations"])


# ---- Article 2: coverage ----

@pytest.mark.parametrize("zone,ok,bad", [
    ("R1", 100, 101),   # 50%
    ("R2", 120, 121),   # 60%
    ("C", 160, 161),    # 80%
])
def test_coverage_limits(zone, ok, bad):
    assert v(safe(zone=zone, footprint_m2=ok, floor_area_m2=ok)) == []
    assert v(safe(zone=zone, footprint_m2=bad, floor_area_m2=bad)) == ["A-2"]


# ---- Article 3: corner lot bonus (+10 percentage points) ----

@pytest.mark.parametrize("zone,ok,bad", [
    ("R1", 120, 121),   # 60%
    ("R2", 140, 141),   # 70%
    ("C", 180, 181),    # 90%
])
def test_corner_lot_adds_ten_points(zone, ok, bad):
    assert v(safe(zone=zone, corner_lot=True, footprint_m2=ok, floor_area_m2=ok)) == []
    assert v(safe(zone=zone, corner_lot=True, footprint_m2=bad, floor_area_m2=bad)) == ["A-2"]


def test_corner_bonus_is_additive_not_multiplicative():
    # 58% would fail a 50% * 1.1 = 55% reading. It passes the binding 60% reading.
    assert v(safe(corner_lot=True, footprint_m2=116, floor_area_m2=116)) == []
    assert v(safe(corner_lot=False, footprint_m2=116, floor_area_m2=116)) == ["A-2"]


# ---- Article 4: floor area ratio ----

@pytest.mark.parametrize("zone,ok,bad", [
    ("R1", 200, 201),   # 100%
    ("R2", 400, 401),   # 200%
    ("C", 800, 801),    # 400%
])
def test_far_limits(zone, ok, bad):
    assert v(safe(zone=zone, floor_area_m2=ok)) == []
    assert v(safe(zone=zone, floor_area_m2=bad)) == ["A-4"]


# ---- Article 5: road-width FAR cap ----

def test_road_cap_r1():
    # road 2 m -> 80%
    assert v(safe(road_width_m=2.0, floor_area_m2=160)) == []
    assert v(safe(road_width_m=2.0, floor_area_m2=161)) == ["A-5"]


def test_road_cap_r2_fractional_width():
    # road 4.5 m -> 180%
    assert v(safe(zone="R2", road_width_m=4.5, floor_area_m2=360)) == []
    assert v(safe(zone="R2", road_width_m=4.5, floor_area_m2=361)) == ["A-5"]


def test_road_cap_commercial_uses_60_percent():
    # road 5 m -> 300% in C (would be 200% at 40%)
    assert v(safe(zone="C", road_width_m=5.0, floor_area_m2=600)) == []
    assert v(safe(zone="C", road_width_m=5.0, floor_area_m2=601)) == ["A-5"]


def test_road_cap_not_applied_at_12m():
    # 12 m is not "narrower than 12 m". In C, 12*60% = 720% < 400%? No, so use R2:
    # R2 at 12 m would give 480%. Art. 4 still caps at 200%.
    assert v(safe(zone="R2", road_width_m=12.0, floor_area_m2=400)) == []
    # at 11.9 m in R1: 476% > 100%, so only Art. 4 applies.
    assert v(safe(road_width_m=11.9, floor_area_m2=201)) == ["A-4"]


def test_road_cap_just_below_12m_binds_in_c():
    # C, road 6 m -> 360% < 400%.
    assert v(safe(zone="C", road_width_m=6.0, floor_area_m2=720)) == []
    assert v(safe(zone="C", road_width_m=6.0, floor_area_m2=780)) == ["A-5"]
    assert v(safe(zone="C", road_width_m=12.0, floor_area_m2=780)) == []


def test_both_far_articles_can_fail():
    assert set(v(safe(road_width_m=2.0, floor_area_m2=201))) == {"A-4", "A-5"}


# ---- Article 6: height ----

@pytest.mark.parametrize("zone,ok,bad", [("R1", 10.0, 10.01), ("R2", 20.0, 20.5)])
def test_height_limits(zone, ok, bad):
    assert v(safe(zone=zone, height_m=ok)) == []
    assert v(safe(zone=zone, height_m=bad)) == ["A-6"]


def test_no_height_limit_in_commercial():
    assert v(safe(zone="C", height_m=150.0)) == []


# ---- Article 7: R1 setbacks ----

def test_r1_setbacks_boundary_ok():
    assert v(safe(setback_front_m=1.0, setback_side_m=1.0)) == []


@pytest.mark.parametrize("front,side", [(0.99, 3.0), (3.0, 0.5), (0.0, 0.0)])
def test_r1_setback_violation(front, side):
    assert v(safe(setback_front_m=front, setback_side_m=side)) == ["A-7"]


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_setbacks_not_required_outside_r1(zone):
    assert v(safe(zone=zone, setback_front_m=0.0, setback_side_m=0.0)) == []


# ---- Article 8: apartment parking ----

def test_ten_units_no_parking_needed():
    assert v(safe(use="apartment", dwelling_units=10, parking_spaces=0)) == []


@pytest.mark.parametrize("units,required", [(11, 4), (12, 4), (13, 5), (30, 10)])
def test_parking_rounded_up(units, required):
    assert v(safe(use="apartment", dwelling_units=units, parking_spaces=required)) == []
    assert v(safe(use="apartment", dwelling_units=units, parking_spaces=required - 1)) == ["A-8"]


@pytest.mark.parametrize("use", ["house", "shop", "office"])
def test_parking_only_for_apartments(use):
    assert v(safe(use=use, dwelling_units=20, parking_spaces=0)) == []

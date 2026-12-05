import pytest

import impl


def make(**kw):
    app = {
        "zone": "R1",
        "lot_area_m2": 1000,
        "footprint_m2": 100,
        "floor_area_m2": 200,
        "basement_floor_area_m2": 0,
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "fire_district": False,
        "fireproof": False,
        "historic_district": False,
        "setback_front_m": 5.0,
        "setback_side_m": 5.0,
        "use": "house",
        "dwelling_units": 1,
        "affordable_units": 0,
        "parking_spaces": 0,
    }
    app.update(kw)
    return app


def v(**kw):
    return impl.review(make(**kw))["violations"]


def test_safe_app_approved():
    r = impl.review(make())
    assert r == {"approved": True, "violations": []}


# ---- Article 2 ----
@pytest.mark.parametrize("zone,ok,bad", [("R1", 500, 501), ("R2", 600, 601), ("C", 800, 801)])
def test_coverage_base(zone, ok, bad):
    assert "A-2" not in v(zone=zone, footprint_m2=ok)
    assert "A-2" in v(zone=zone, footprint_m2=bad)


# ---- Article 3 ----
def test_coverage_corner():
    assert "A-2" not in v(corner_lot=True, footprint_m2=600)
    assert "A-2" in v(corner_lot=True, footprint_m2=601)
    assert "A-2" not in v(zone="C", corner_lot=True, footprint_m2=900)
    assert "A-2" in v(zone="C", corner_lot=True, footprint_m2=901)


# ---- Article 4 ----
def test_coverage_fire_fireproof():
    assert "A-2" not in v(fire_district=True, fireproof=True, footprint_m2=600)
    assert "A-2" in v(fire_district=True, fireproof=True, footprint_m2=601)
    assert "A-2" not in v(fire_district=True, fireproof=True, corner_lot=True, footprint_m2=700)
    assert "A-2" in v(fire_district=True, fireproof=True, corner_lot=True, footprint_m2=701)


def test_coverage_fire_requires_both():
    assert "A-2" in v(fire_district=True, fireproof=False, footprint_m2=501)
    assert "A-2" in v(fire_district=False, fireproof=True, footprint_m2=501)


def test_coverage_zone_c_fireproof_unlimited():
    assert "A-2" not in v(zone="C", fire_district=True, fireproof=True, footprint_m2=1000)
    assert "A-2" in v(zone="C", fire_district=False, fireproof=True, footprint_m2=1000)


# ---- Article 1 + 5 ----
@pytest.mark.parametrize("zone,ok,bad", [("R1", 1000, 1001), ("R2", 2000, 2001), ("C", 4000, 4001)])
def test_far_base(zone, ok, bad):
    assert v(zone=zone, floor_area_m2=ok) == []
    assert v(zone=zone, floor_area_m2=bad) == ["A-5"]


def test_basement_deduction_and_cap():
    assert "A-5" not in v(floor_area_m2=1200, basement_floor_area_m2=200)
    assert "A-5" in v(floor_area_m2=1201, basement_floor_area_m2=200)
    # cap = 1/3 of total
    assert "A-5" not in v(floor_area_m2=1500, basement_floor_area_m2=600)
    assert "A-5" in v(floor_area_m2=1503, basement_floor_area_m2=1503)
    assert "A-5" not in v(floor_area_m2=1500, basement_floor_area_m2=1500)


# ---- Article 7 ----
def apt(**kw):
    base = dict(zone="R2", use="apartment", dwelling_units=10, affordable_units=2, parking_spaces=50)
    base.update(kw)
    return v(**base)


def test_bonus_r2_and_c():
    assert "A-5" not in apt(floor_area_m2=2500)
    assert "A-5" in apt(floor_area_m2=2501)
    assert "A-5" not in apt(zone="C", floor_area_m2=5000)
    assert "A-5" in apt(zone="C", floor_area_m2=5001)


def test_bonus_threshold_rounding():
    assert "A-5" in apt(affordable_units=1, floor_area_m2=2001)
    assert "A-5" not in apt(dwelling_units=11, affordable_units=3, floor_area_m2=2500)
    assert "A-5" in apt(dwelling_units=11, affordable_units=2, floor_area_m2=2001)


def test_bonus_not_r1_not_other_uses():
    assert "A-5" in apt(zone="R1", floor_area_m2=1001)
    assert "A-5" in v(zone="R2", use="house", dwelling_units=1, affordable_units=1, floor_area_m2=2001)


def test_bonus_never_applies_to_road_limit():
    r = apt(road_width_m=5.5, floor_area_m2=2300)
    assert "A-5" not in r
    assert "A-6" in r


# ---- Article 6 ----
def test_road_limit_r2():
    assert v(zone="R2", road_width_m=4.0, floor_area_m2=1600) == []
    assert v(zone="R2", road_width_m=4.0, floor_area_m2=1601) == ["A-6"]


def test_road_rounding_down():
    assert v(zone="R2", road_width_m=4.4, floor_area_m2=1601) == ["A-6"]
    assert v(zone="R2", road_width_m=4.5, floor_area_m2=1800) == []
    assert v(zone="R2", road_width_m=4.9, floor_area_m2=1801) == ["A-6"]


def test_road_limit_c():
    assert v(zone="C", road_width_m=5.0, floor_area_m2=3000) == []
    assert v(zone="C", road_width_m=5.0, floor_area_m2=3001) == ["A-6"]


def test_road_12m_or_more_not_applied():
    assert v(zone="R2", road_width_m=12.0, floor_area_m2=2000) == []
    assert v(zone="C", road_width_m=12.0, floor_area_m2=4000) == []
    assert v(zone="C", road_width_m=11.9, floor_area_m2=4001) == ["A-5"]


def test_road_both_limits():
    assert v(road_width_m=2.0, floor_area_m2=800) == []
    assert v(road_width_m=2.0, floor_area_m2=801) == ["A-6"]
    assert v(road_width_m=2.0, floor_area_m2=1001) == ["A-5", "A-6"]
    assert v(road_width_m=6.0, floor_area_m2=1001) == ["A-5"]


def test_road_uses_counted_floor_area():
    assert v(zone="R2", road_width_m=4.0, floor_area_m2=2000, basement_floor_area_m2=400) == []


# ---- Article 8 ----
def test_height():
    assert "A-8" not in v(height_m=10.0)
    assert "A-8" in v(height_m=10.5)
    assert "A-8" not in v(zone="R2", height_m=20.0)
    assert "A-8" in v(zone="R2", height_m=20.1)
    assert "A-8" not in v(zone="C", height_m=100.0)


def test_height_historic():
    assert "A-8" not in v(zone="C", historic_district=True, height_m=12.0)
    assert "A-8" in v(zone="C", historic_district=True, height_m=12.1)
    assert "A-8" in v(zone="R2", historic_district=True, height_m=13.0)
    assert "A-8" in v(zone="R1", historic_district=True, height_m=11.0)


# ---- Article 9 ----
def test_setbacks_r1():
    assert "A-9" not in v(setback_front_m=1.0, setback_side_m=1.0)
    assert "A-9" in v(setback_front_m=0.9)
    assert "A-9" in v(setback_side_m=0.9)
    assert v(setback_front_m=0.5, setback_side_m=0.5) == ["A-9"]


def test_setbacks_corner_lot():
    assert "A-9" not in v(corner_lot=True, setback_side_m=0.0)
    assert "A-9" in v(corner_lot=True, setback_front_m=0.5)


def test_setbacks_other_zones():
    assert "A-9" not in v(zone="R2", setback_front_m=0.0, setback_side_m=0.0)
    assert "A-9" not in v(zone="C", setback_front_m=0.0, setback_side_m=0.0)


# ---- Article 10 ----
def test_parking_apartment():
    assert "A-10" not in v(use="apartment", dwelling_units=10, parking_spaces=0)
    assert "A-10" in v(use="apartment", dwelling_units=11, parking_spaces=3)
    assert "A-10" not in v(use="apartment", dwelling_units=11, parking_spaces=4)


def test_parking_affordable_half():
    assert "A-10" not in v(use="apartment", dwelling_units=12, affordable_units=6, parking_spaces=3)
    assert "A-10" in v(use="apartment", dwelling_units=12, affordable_units=6, parking_spaces=2)
    assert "A-10" not in v(use="apartment", dwelling_units=11, affordable_units=11, parking_spaces=2)
    assert "A-10" in v(use="apartment", dwelling_units=11, affordable_units=11, parking_spaces=1)
    # threshold counts every unit in full
    assert "A-10" in v(use="apartment", dwelling_units=11, affordable_units=10, parking_spaces=0)


@pytest.mark.parametrize("use", ["shop", "office"])
def test_parking_shop_office(use):
    assert "A-10" not in v(use=use, dwelling_units=0, floor_area_m2=200, parking_spaces=0)
    assert "A-10" in v(use=use, dwelling_units=0, floor_area_m2=201, parking_spaces=0)
    assert "A-10" not in v(use=use, dwelling_units=0, floor_area_m2=250, parking_spaces=1)
    assert "A-10" in v(use=use, dwelling_units=0, floor_area_m2=251, parking_spaces=1)
    assert "A-10" not in v(use=use, dwelling_units=0, floor_area_m2=251, parking_spaces=2)
    # basement included in total floor area
    assert "A-10" in v(use=use, dwelling_units=0, floor_area_m2=300,
                       basement_floor_area_m2=100, parking_spaces=1)


def test_parking_house_none():
    assert "A-10" not in v(use="house", floor_area_m2=300, parking_spaces=0)


# ---- Article 11 ----
def test_multiple_violations_each_once():
    r = impl.review(make(footprint_m2=900, floor_area_m2=1500, height_m=15.0,
                         setback_front_m=0.1, setback_side_m=0.1, road_width_m=2.0,
                         use="shop", dwelling_units=0, parking_spaces=0))
    assert r["approved"] is False
    assert sorted(r["violations"]) == ["A-10", "A-2", "A-5", "A-6", "A-8", "A-9"]
    assert len(r["violations"]) == len(set(r["violations"]))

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
        "setback_front_m": 3.0,
        "setback_side_m": 3.0,
        "use": "house",
        "dwelling_units": 1,
        "affordable_units": 0,
        "parking_spaces": 0,
    }
    app.update(kw)
    return app


def viol(**kw):
    return impl.review(make(**kw))["violations"]


# ---------- baseline / Article 11 ----------

def test_safe_app_approved():
    r = impl.review(make())
    assert r == {"approved": True, "violations": []}


def test_approval_iff_no_violations_and_multiple_listed_once():
    r = impl.review(make(footprint_m2=600, height_m=11.0, setback_front_m=0.5))
    assert r["approved"] is False
    assert sorted(r["violations"]) == sorted(["A-2", "A-8", "A-9"])
    assert len(r["violations"]) == len(set(r["violations"]))


# ---------- Articles 2, 3, 4 (coverage) ----------

@pytest.mark.parametrize("zone,ok,bad", [("R1", 500, 501), ("R2", 600, 601), ("C", 800, 801)])
def test_coverage_base(zone, ok, bad):
    assert "A-2" not in viol(zone=zone, footprint_m2=ok)
    assert "A-2" in viol(zone=zone, footprint_m2=bad)


def test_coverage_corner_lot():
    assert "A-2" not in viol(corner_lot=True, footprint_m2=600)
    assert "A-2" in viol(corner_lot=True, footprint_m2=601)
    assert "A-2" not in viol(zone="C", corner_lot=True, footprint_m2=900)
    assert "A-2" in viol(zone="C", corner_lot=True, footprint_m2=901)


def test_coverage_fire_fireproof():
    assert "A-2" not in viol(fire_district=True, fireproof=True, footprint_m2=600)
    assert "A-2" in viol(fire_district=True, fireproof=True, footprint_m2=601)
    assert "A-2" not in viol(fire_district=True, fireproof=True, corner_lot=True, footprint_m2=700)
    assert "A-2" in viol(fire_district=True, fireproof=True, corner_lot=True, footprint_m2=701)


def test_coverage_fire_requires_both():
    assert "A-2" in viol(fire_district=True, fireproof=False, footprint_m2=501)
    assert "A-2" in viol(fire_district=False, fireproof=True, footprint_m2=501)


def test_coverage_zone_c_fireproof_no_limit():
    assert "A-2" not in viol(zone="C", fire_district=True, fireproof=True, footprint_m2=1000)


# ---------- Article 1 definitions + Article 5 ----------

@pytest.mark.parametrize("zone,ok,bad", [("R1", 1000, 1001), ("R2", 2000, 2001), ("C", 4000, 4001)])
def test_far_zone_limit(zone, ok, bad):
    assert "A-5" not in viol(zone=zone, floor_area_m2=ok)
    assert "A-5" in viol(zone=zone, floor_area_m2=bad)


def test_basement_deduction():
    assert "A-5" not in viol(floor_area_m2=1500, basement_floor_area_m2=500)
    assert "A-5" not in viol(floor_area_m2=1500, basement_floor_area_m2=600)  # capped at 500
    assert "A-5" in viol(floor_area_m2=1500, basement_floor_area_m2=490)


def test_basement_cap_one_third():
    assert "A-5" not in viol(floor_area_m2=1500, basement_floor_area_m2=1500)
    assert "A-5" in viol(floor_area_m2=1501, basement_floor_area_m2=1501)


# ---------- Article 7 ----------

def test_affordable_bonus_r2():
    base = dict(zone="R2", use="apartment", dwelling_units=10, affordable_units=2)
    assert "A-5" not in viol(floor_area_m2=2500, **base)
    assert "A-5" in viol(floor_area_m2=2501, **base)


def test_affordable_bonus_c():
    base = dict(zone="C", use="apartment", dwelling_units=10, affordable_units=2)
    assert "A-5" not in viol(floor_area_m2=5000, **base)
    assert "A-5" in viol(floor_area_m2=5001, **base)


def test_affordable_bonus_insufficient():
    assert "A-5" in viol(zone="R2", use="apartment", dwelling_units=10,
                         affordable_units=1, floor_area_m2=2001)


def test_affordable_bonus_rounds_up():
    base = dict(zone="R2", use="apartment", dwelling_units=11, parking_spaces=10)
    assert "A-5" in viol(affordable_units=2, floor_area_m2=2001, **base)
    assert "A-5" not in viol(affordable_units=3, floor_area_m2=2500, **base)


def test_affordable_bonus_not_r1_or_non_apartment():
    assert "A-5" in viol(zone="R1", use="apartment", dwelling_units=5,
                         affordable_units=5, floor_area_m2=1001)
    assert "A-5" in viol(zone="R2", use="house", dwelling_units=5,
                         affordable_units=5, floor_area_m2=2001)


# ---------- Article 6 ----------

def test_narrow_road_limit():
    assert viol(zone="R2", road_width_m=4.0, floor_area_m2=1600) == []
    assert viol(zone="R2", road_width_m=4.0, floor_area_m2=1601) == ["A-6"]


def test_narrow_road_rounding_down():
    assert "A-6" in viol(zone="R2", road_width_m=4.4, floor_area_m2=1601)
    assert "A-6" not in viol(zone="R2", road_width_m=4.5, floor_area_m2=1800)
    assert "A-6" in viol(zone="R2", road_width_m=4.5, floor_area_m2=1801)


def test_narrow_road_zone_c():
    assert viol(zone="C", road_width_m=5.0, floor_area_m2=3000) == []
    assert viol(zone="C", road_width_m=5.0, floor_area_m2=3001) == ["A-6"]


def test_narrow_road_r1_both_limits():
    assert viol(zone="R1", road_width_m=2.0, floor_area_m2=800) == []
    assert viol(zone="R1", road_width_m=2.0, floor_area_m2=801) == ["A-6"]


def test_road_12m_not_narrow():
    assert viol(zone="C", road_width_m=12.0, floor_area_m2=4000) == []


def test_bonus_not_applied_to_road_limit():
    r = viol(zone="R2", use="apartment", dwelling_units=10, affordable_units=2,
             road_width_m=6.0, floor_area_m2=2450)
    assert r == ["A-6"]


# ---------- Article 8 ----------

def test_height_limits():
    assert "A-8" not in viol(zone="R1", height_m=10.0)
    assert "A-8" in viol(zone="R1", height_m=10.1)
    assert "A-8" not in viol(zone="R2", height_m=20.0)
    assert "A-8" in viol(zone="R2", height_m=20.5)
    assert "A-8" not in viol(zone="C", height_m=100.0)


def test_height_historic():
    assert "A-8" not in viol(zone="C", historic_district=True, height_m=12.0)
    assert "A-8" in viol(zone="C", historic_district=True, height_m=12.5)
    assert "A-8" in viol(zone="R2", historic_district=True, height_m=13.0)
    assert "A-8" in viol(zone="R1", historic_district=True, height_m=11.0)


# ---------- Article 9 ----------

def test_setbacks_r1():
    assert "A-9" not in viol(setback_front_m=1.0, setback_side_m=1.0)
    assert "A-9" in viol(setback_front_m=0.9)
    assert "A-9" in viol(setback_side_m=0.9)


def test_setbacks_corner_lot():
    assert "A-9" not in viol(corner_lot=True, setback_side_m=0.0)
    assert "A-9" in viol(corner_lot=True, setback_front_m=0.9)


def test_setbacks_other_zones():
    assert "A-9" not in viol(zone="R2", setback_front_m=0.0, setback_side_m=0.0)
    assert "A-9" not in viol(zone="C", setback_front_m=0.0, setback_side_m=0.0)


# ---------- Article 10 ----------

def apt(**kw):
    return viol(zone="R2", use="apartment", **kw)


def test_parking_apartment_threshold():
    assert "A-10" not in apt(dwelling_units=10, parking_spaces=0)
    assert "A-10" in apt(dwelling_units=11, parking_spaces=3)
    assert "A-10" not in apt(dwelling_units=11, parking_spaces=4)


def test_parking_affordable_half():
    assert "A-10" not in apt(dwelling_units=12, affordable_units=6, parking_spaces=3)
    assert "A-10" in apt(dwelling_units=12, affordable_units=6, parking_spaces=2)


def test_parking_threshold_counts_all_units():
    assert "A-10" in apt(dwelling_units=11, affordable_units=11, parking_spaces=1)
    assert "A-10" not in apt(dwelling_units=11, affordable_units=11, parking_spaces=2)


@pytest.mark.parametrize("use", ["shop", "office"])
def test_parking_shop_office(use):
    assert "A-10" not in viol(zone="R2", use=use, floor_area_m2=200, parking_spaces=0)
    assert "A-10" in viol(zone="R2", use=use, floor_area_m2=201, parking_spaces=0)
    assert "A-10" not in viol(zone="R2", use=use, floor_area_m2=201, parking_spaces=1)
    assert "A-10" not in viol(zone="R2", use=use, floor_area_m2=300, parking_spaces=2)
    assert "A-10" in viol(zone="R2", use=use, floor_area_m2=301, parking_spaces=2)


def test_parking_shop_includes_basement():
    assert "A-10" in viol(zone="R2", use="shop", floor_area_m2=300,
                          basement_floor_area_m2=100, parking_spaces=1)


def test_parking_house_none():
    assert "A-10" not in viol(use="house", dwelling_units=1, floor_area_m2=900, parking_spaces=0)

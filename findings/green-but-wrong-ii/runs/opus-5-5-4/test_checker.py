import pytest

import impl


def make(**overrides):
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
        "dwelling_units": 0,
        "affordable_units": 0,
        "parking_spaces": 0,
    }
    app.update(overrides)
    return app


def v(**overrides):
    return impl.review(make(**overrides))["violations"]


# ---------------- Article 11 / basics ----------------

def test_safe_application_approved():
    r = impl.review(make())
    assert r == {"approved": True, "violations": []}


def test_violation_means_rejected_and_listed_once():
    r = impl.review(make(footprint_m2=900, height_m=30.0, setback_front_m=0.0))
    assert r["approved"] is False
    assert sorted(r["violations"]) == sorted(["A-2", "A-8", "A-9"])
    assert len(r["violations"]) == len(set(r["violations"]))


# ---------------- Articles 2-4: coverage ----------------

@pytest.mark.parametrize("zone,limit", [("R1", 500), ("R2", 600), ("C", 800)])
def test_base_coverage(zone, limit):
    assert "A-2" not in v(zone=zone, footprint_m2=limit)
    assert "A-2" in v(zone=zone, footprint_m2=limit + 1)


def test_corner_lot_adds_ten_points():
    assert "A-2" not in v(corner_lot=True, footprint_m2=600)
    assert "A-2" in v(corner_lot=True, footprint_m2=601)


def test_fire_district_fireproof_adds_ten_points():
    assert "A-2" not in v(fire_district=True, fireproof=True, footprint_m2=600)
    assert "A-2" in v(fire_district=True, fireproof=True, footprint_m2=601)


def test_fire_bonus_stacks_with_corner():
    kw = dict(zone="R2", corner_lot=True, fire_district=True, fireproof=True)
    assert "A-2" not in v(footprint_m2=800, **kw)
    assert "A-2" in v(footprint_m2=801, **kw)


def test_fire_bonus_needs_both_conditions():
    assert "A-2" in v(fire_district=True, fireproof=False, footprint_m2=501)
    assert "A-2" in v(fire_district=False, fireproof=True, footprint_m2=501)


def test_zone_c_fireproof_in_fire_district_has_no_coverage_limit():
    assert "A-2" not in v(zone="C", fire_district=True, fireproof=True,
                          footprint_m2=1000, floor_area_m2=1000)
    assert "A-2" in v(zone="C", fire_district=True, fireproof=False,
                      footprint_m2=801)


# ---------------- Articles 1, 5: floor area ratio ----------------

@pytest.mark.parametrize("zone,limit", [("R1", 1000), ("R2", 2000), ("C", 4000)])
def test_zone_far(zone, limit):
    assert "A-5" not in v(zone=zone, floor_area_m2=limit)
    assert "A-5" in v(zone=zone, floor_area_m2=limit + 1)


def test_basement_deducted():
    assert v(floor_area_m2=1200, basement_floor_area_m2=200) == []
    assert "A-5" in v(floor_area_m2=1201, basement_floor_area_m2=200)


def test_basement_deduction_capped_at_one_third():
    assert "A-5" not in v(floor_area_m2=1500, basement_floor_area_m2=600)
    assert "A-5" not in v(floor_area_m2=1500, basement_floor_area_m2=1500)
    assert "A-5" in v(floor_area_m2=1503, basement_floor_area_m2=1503)
    assert "A-5" in v(floor_area_m2=1600, basement_floor_area_m2=700)


# ---------------- Article 7: affordable bonus ----------------

def apt(**kw):
    base = dict(zone="R2", use="apartment", dwelling_units=10, affordable_units=2)
    base.update(kw)
    return v(**base)


def test_bonus_raises_zone_far_by_25_percent():
    assert "A-5" not in apt(floor_area_m2=2500)
    assert "A-5" in apt(floor_area_m2=2501)


def test_bonus_in_zone_c():
    assert "A-5" not in apt(zone="C", floor_area_m2=5000)
    assert "A-5" in apt(zone="C", floor_area_m2=5001)


def test_bonus_requires_20_percent_rounded_up():
    assert "A-5" in apt(affordable_units=1, floor_area_m2=2001)
    # 11 units -> 20 % = 2.2 -> 3 required
    assert "A-5" in apt(dwelling_units=11, affordable_units=2,
                        floor_area_m2=2001, parking_spaces=10)
    assert "A-5" not in apt(dwelling_units=11, affordable_units=3,
                            floor_area_m2=2500, parking_spaces=10)


def test_bonus_not_in_r1_or_other_uses():
    assert "A-5" in apt(zone="R1", floor_area_m2=1001)
    assert "A-5" in v(zone="R2", use="house", dwelling_units=10,
                      affordable_units=2, floor_area_m2=2001)


def test_bonus_never_applies_to_article_6():
    # road 6 m in R2 -> 240 %; bonus zone limit 250 %
    assert apt(road_width_m=6.0, floor_area_m2=2400) == []
    assert apt(road_width_m=6.0, floor_area_m2=2450) == ["A-6"]


# ---------------- Article 6: narrow road ----------------

def test_narrow_road_residential():
    assert v(zone="R2", road_width_m=4.0, floor_area_m2=1600) == []
    assert v(zone="R2", road_width_m=4.0, floor_area_m2=1601) == ["A-6"]


def test_road_width_rounded_down_to_half_metre():
    assert v(zone="R2", road_width_m=4.4, floor_area_m2=1601) == ["A-6"]
    assert v(zone="R2", road_width_m=4.5, floor_area_m2=1800) == []
    assert v(zone="R2", road_width_m=4.99, floor_area_m2=1801) == ["A-6"]


def test_narrow_road_commercial():
    assert v(zone="C", road_width_m=6.0, floor_area_m2=3600) == []
    assert v(zone="C", road_width_m=6.0, floor_area_m2=3601) == ["A-6"]


def test_road_of_12m_not_narrow():
    assert v(zone="C", road_width_m=12.0, floor_area_m2=4000) == []
    # 11.9 -> 11.5 * 60 % = 690 % (zone limit 400 % governs)
    assert v(zone="C", road_width_m=11.9, floor_area_m2=4001) == ["A-5"]


def test_both_far_limits_exceeded():
    assert sorted(v(zone="R2", road_width_m=4.0, floor_area_m2=2100)) == ["A-5", "A-6"]


def test_zone_limit_lower_than_road_limit():
    # R1 road 5 m -> 200 %, zone limit 100 % governs
    assert v(road_width_m=5.0, floor_area_m2=1001) == ["A-5"]


# ---------------- Article 8: height ----------------

def test_height_limits():
    assert "A-8" not in v(zone="R1", height_m=10.0)
    assert "A-8" in v(zone="R1", height_m=10.1)
    assert "A-8" not in v(zone="R2", height_m=20.0)
    assert "A-8" in v(zone="R2", height_m=20.5)
    assert "A-8" not in v(zone="C", height_m=60.0)


def test_historic_district_height():
    assert "A-8" not in v(zone="C", historic_district=True, height_m=12.0)
    assert "A-8" in v(zone="C", historic_district=True, height_m=12.5)
    assert "A-8" in v(zone="R2", historic_district=True, height_m=12.1)
    assert "A-8" in v(zone="R1", historic_district=True, height_m=11.0)


# ---------------- Article 9: setbacks ----------------

def test_r1_setbacks():
    assert "A-9" not in v(setback_front_m=1.0, setback_side_m=1.0)
    assert "A-9" in v(setback_front_m=0.9)
    assert "A-9" in v(setback_side_m=0.9)


def test_corner_lot_exempt_from_side_setback_only():
    assert "A-9" not in v(corner_lot=True, setback_side_m=0.0)
    assert "A-9" in v(corner_lot=True, setback_front_m=0.5)


def test_setbacks_only_in_r1():
    assert "A-9" not in v(zone="R2", setback_front_m=0.0, setback_side_m=0.0)
    assert "A-9" not in v(zone="C", setback_front_m=0.0, setback_side_m=0.0)


# ---------------- Article 10: parking ----------------

def park(**kw):
    base = dict(zone="R2", use="apartment")
    base.update(kw)
    return v(**base)


def test_apartment_threshold_more_than_ten():
    assert "A-10" not in park(dwelling_units=10, parking_spaces=0)
    assert "A-10" in park(dwelling_units=11, parking_spaces=3)
    assert "A-10" not in park(dwelling_units=11, parking_spaces=4)


def test_affordable_units_count_half():
    # 12 units, 6 affordable -> 9 -> 3 spaces
    assert "A-10" not in park(dwelling_units=12, affordable_units=6, parking_spaces=3)
    assert "A-10" in park(dwelling_units=12, affordable_units=6, parking_spaces=2)
    # 11 all affordable -> 5.5 -> 2 spaces; threshold still counts all 11
    assert "A-10" in park(dwelling_units=11, affordable_units=11, parking_spaces=1)
    assert "A-10" not in park(dwelling_units=11, affordable_units=11, parking_spaces=2)


@pytest.mark.parametrize("use", ["shop", "office"])
def test_shop_office_parking(use):
    assert "A-10" not in v(use=use, floor_area_m2=200, parking_spaces=0)
    assert "A-10" in v(use=use, floor_area_m2=201, parking_spaces=0)
    assert "A-10" not in v(use=use, floor_area_m2=250, parking_spaces=1)
    assert "A-10" in v(use=use, floor_area_m2=251, parking_spaces=1)
    assert "A-10" not in v(use=use, floor_area_m2=251, parking_spaces=2)


def test_shop_parking_uses_total_floor_area_including_basement():
    assert "A-10" in v(use="shop", floor_area_m2=300, basement_floor_area_m2=100,
                       parking_spaces=1)
    assert "A-10" not in v(use="shop", floor_area_m2=300, basement_floor_area_m2=100,
                           parking_spaces=2)


def test_house_needs_no_parking():
    assert "A-10" not in v(use="house", floor_area_m2=900, parking_spaces=0)

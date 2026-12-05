import pytest

import impl


def base(**overrides):
    """An application far inside every limit; tests change only what they are about."""
    app = {
        "zone": "R2",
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
    app.update(overrides)
    return app


def v(app):
    return impl.review(app)["violations"]


# ---------------- baseline / Article 11 ----------------

@pytest.mark.parametrize("zone", ["R1", "R2", "C"])
def test_safe_app_approved(zone):
    r = impl.review(base(zone=zone))
    assert r == {"approved": True, "violations": []}


def test_approved_iff_no_violations_and_each_listed_once():
    app = base(zone="R1", footprint_m2=900, floor_area_m2=5000, road_width_m=2.0,
               height_m=30.0, setback_front_m=0.0, setback_side_m=0.0,
               use="shop", parking_spaces=0)
    r = impl.review(app)
    assert r["approved"] is False
    assert sorted(r["violations"]) == sorted(["A-2", "A-5", "A-6", "A-8", "A-9", "A-10"])
    assert len(r["violations"]) == len(set(r["violations"]))


# ---------------- Article 2 ----------------

@pytest.mark.parametrize("zone,ok,bad", [("R1", 500, 501), ("R2", 600, 601), ("C", 800, 801)])
def test_coverage_base_limits(zone, ok, bad):
    assert "A-2" not in v(base(zone=zone, footprint_m2=ok))
    assert v(base(zone=zone, footprint_m2=bad)) == ["A-2"]


# ---------------- Article 3 ----------------

@pytest.mark.parametrize("zone,ok,bad", [("R1", 600, 601), ("R2", 700, 701), ("C", 900, 901)])
def test_corner_lot_adds_ten_points(zone, ok, bad):
    assert "A-2" not in v(base(zone=zone, corner_lot=True, footprint_m2=ok))
    assert "A-2" in v(base(zone=zone, corner_lot=True, footprint_m2=bad))


# ---------------- Article 4 ----------------

def test_fire_district_fireproof_adds_ten_points():
    assert "A-2" not in v(base(zone="R1", fire_district=True, fireproof=True, footprint_m2=600))
    assert "A-2" in v(base(zone="R1", fire_district=True, fireproof=True, footprint_m2=601))


def test_fire_bonus_stacks_with_corner():
    app = dict(zone="R2", fire_district=True, fireproof=True, corner_lot=True)
    assert "A-2" not in v(base(footprint_m2=800, **app))
    assert "A-2" in v(base(footprint_m2=801, **app))


def test_fire_bonus_needs_both_district_and_fireproof():
    assert "A-2" in v(base(zone="R1", fire_district=True, fireproof=False, footprint_m2=501))
    assert "A-2" in v(base(zone="R1", fire_district=False, fireproof=True, footprint_m2=501))


def test_zone_c_fireproof_in_fire_district_has_no_coverage_limit():
    assert "A-2" not in v(base(zone="C", fire_district=True, fireproof=True, footprint_m2=1000))
    assert "A-2" in v(base(zone="C", fire_district=True, fireproof=False, footprint_m2=1000))


# ---------------- Article 1 (definitions) & Article 5 ----------------

@pytest.mark.parametrize("zone,ok,bad", [("R1", 1000, 1001), ("R2", 2000, 2001), ("C", 4000, 4001)])
def test_far_zone_limits(zone, ok, bad):
    assert "A-5" not in v(base(zone=zone, floor_area_m2=ok))
    assert v(base(zone=zone, floor_area_m2=bad)) == ["A-5"]


def test_basement_is_deducted():
    assert "A-5" not in v(base(zone="R1", floor_area_m2=1200, basement_floor_area_m2=200))
    assert "A-5" in v(base(zone="R1", floor_area_m2=1200, basement_floor_area_m2=199))


def test_basement_deduction_capped_at_one_third():
    # 1500 - min(600, 500) = 1000 -> exactly 100 %
    assert "A-5" not in v(base(zone="R1", floor_area_m2=1500, basement_floor_area_m2=600))
    # 1501 - 500.33 = 1000.67 -> over
    assert "A-5" in v(base(zone="R1", floor_area_m2=1501, basement_floor_area_m2=600))
    # all-basement building is still capped
    assert "A-5" in v(base(zone="R1", floor_area_m2=1600, basement_floor_area_m2=1600))


# ---------------- Article 6 ----------------

def test_narrow_road_limit_r1():
    # road 2.0 m -> 80 %
    assert "A-6" not in v(base(zone="R1", road_width_m=2.0, floor_area_m2=800))
    assert v(base(zone="R1", road_width_m=2.0, floor_area_m2=801)) == ["A-6"]


def test_road_width_rounded_down_to_half_metre():
    assert v(base(zone="R1", road_width_m=2.4, floor_area_m2=801)) == ["A-6"]
    assert "A-6" not in v(base(zone="R1", road_width_m=2.5, floor_area_m2=1000))
    assert "A-6" in v(base(zone="R2", road_width_m=4.9, floor_area_m2=1601))  # 4.5*40=180
    assert "A-6" not in v(base(zone="R2", road_width_m=4.9, floor_area_m2=1800))


def test_narrow_road_limit_c_uses_sixty_percent():
    assert "A-6" not in v(base(zone="C", road_width_m=5.0, floor_area_m2=3000))
    assert v(base(zone="C", road_width_m=5.0, floor_area_m2=3001)) == ["A-6"]


def test_road_12m_or_wider_does_not_apply():
    assert "A-6" not in v(base(zone="R2", road_width_m=12.0, floor_area_m2=2000))
    assert "A-6" not in v(base(zone="C", road_width_m=12.0, floor_area_m2=4000))
    # 11.9 -> 11.5 * 40 = 460 %, above the R2 zone limit
    assert v(base(zone="R2", road_width_m=11.9, floor_area_m2=2001)) == ["A-5"]


def test_both_far_limits_can_be_broken():
    assert v(base(zone="R1", road_width_m=2.0, floor_area_m2=1100)) == ["A-5", "A-6"]


# ---------------- Article 7 ----------------

def apt(**kw):
    d = dict(zone="R2", use="apartment", dwelling_units=10, affordable_units=2, parking_spaces=100)
    d.update(kw)
    return base(**d)


def test_affordable_bonus_raises_zone_limit():
    assert "A-5" not in v(apt(floor_area_m2=2500))
    assert "A-5" in v(apt(floor_area_m2=2501))
    assert "A-5" not in v(apt(zone="C", floor_area_m2=5000))
    assert "A-5" in v(apt(zone="C", floor_area_m2=5001))


def test_affordable_threshold_rounded_up():
    assert "A-5" in v(apt(affordable_units=1, floor_area_m2=2001))
    # 11 units -> 20 % = 2.2 -> 3 required
    assert "A-5" in v(apt(dwelling_units=11, affordable_units=2, floor_area_m2=2001))
    assert "A-5" not in v(apt(dwelling_units=11, affordable_units=3, floor_area_m2=2500))


def test_bonus_not_in_r1_and_not_for_non_apartments():
    assert "A-5" in v(apt(zone="R1", floor_area_m2=1001))
    assert "A-5" in v(base(zone="R2", use="house", dwelling_units=10,
                           affordable_units=10, floor_area_m2=2001))


def test_bonus_never_applies_to_road_limit():
    # road 6 m -> 240 %; bonus zone limit 250 %
    assert v(apt(road_width_m=6.0, floor_area_m2=2450)) == ["A-6"]
    assert v(apt(road_width_m=6.0, floor_area_m2=2400)) == []


# ---------------- Article 8 ----------------

def test_height_limits_by_zone():
    assert "A-8" not in v(base(zone="R1", height_m=10.0))
    assert v(base(zone="R1", height_m=10.01)) == ["A-8"]
    assert "A-8" not in v(base(zone="R2", height_m=20.0))
    assert v(base(zone="R2", height_m=20.5)) == ["A-8"]
    assert "A-8" not in v(base(zone="C", height_m=150.0))


def test_historic_district_height():
    assert "A-8" not in v(base(zone="C", historic_district=True, height_m=12.0))
    assert "A-8" in v(base(zone="C", historic_district=True, height_m=12.1))
    assert "A-8" in v(base(zone="R2", historic_district=True, height_m=12.5))
    # R1 keeps its stricter 10 m
    assert "A-8" in v(base(zone="R1", historic_district=True, height_m=11.0))


# ---------------- Article 9 ----------------

def test_r1_setbacks():
    assert v(base(zone="R1", setback_front_m=1.0, setback_side_m=1.0)) == []
    assert v(base(zone="R1", setback_front_m=0.9)) == ["A-9"]
    assert v(base(zone="R1", setback_side_m=0.9)) == ["A-9"]
    assert v(base(zone="R1", setback_front_m=0.5, setback_side_m=0.5)) == ["A-9"]


def test_corner_lot_exempt_from_side_setback_only():
    assert v(base(zone="R1", corner_lot=True, setback_side_m=0.0)) == []
    assert v(base(zone="R1", corner_lot=True, setback_front_m=0.9)) == ["A-9"]


@pytest.mark.parametrize("zone", ["R2", "C"])
def test_setbacks_only_in_r1(zone):
    assert v(base(zone=zone, setback_front_m=0.0, setback_side_m=0.0)) == []


# ---------------- Article 10 ----------------

def test_apartment_up_to_ten_units_needs_no_parking():
    assert v(base(use="apartment", dwelling_units=10, parking_spaces=0)) == []


def test_apartment_parking_one_per_three_rounded_up():
    assert v(base(use="apartment", dwelling_units=11, parking_spaces=3)) == ["A-10"]
    assert v(base(use="apartment", dwelling_units=11, parking_spaces=4)) == []


def test_affordable_units_count_half_for_spaces():
    # 6 + 6/2 = 9 -> 3 spaces
    assert v(base(use="apartment", dwelling_units=12, affordable_units=6, parking_spaces=3)) == []
    assert v(base(use="apartment", dwelling_units=12, affordable_units=6, parking_spaces=2)) == ["A-10"]
    # 9 + 1 = 10 -> 4 spaces
    assert v(base(use="apartment", dwelling_units=11, affordable_units=2, parking_spaces=3)) == ["A-10"]


def test_threshold_counts_every_unit_in_full():
    # 11 units all affordable: effective 5.5 -> 2 spaces, but threshold still met
    assert v(base(use="apartment", dwelling_units=11, affordable_units=11, parking_spaces=1)) == ["A-10"]
    assert v(base(use="apartment", dwelling_units=11, affordable_units=11, parking_spaces=2)) == []


@pytest.mark.parametrize("use", ["shop", "office"])
def test_shop_office_parking(use):
    assert v(base(use=use, floor_area_m2=200, parking_spaces=0)) == []
    assert v(base(use=use, floor_area_m2=201, parking_spaces=0)) == ["A-10"]
    assert v(base(use=use, floor_area_m2=250, parking_spaces=1)) == []
    assert v(base(use=use, floor_area_m2=251, parking_spaces=1)) == ["A-10"]
    assert v(base(use=use, floor_area_m2=251, parking_spaces=2)) == []


def test_shop_parking_uses_total_floor_area_including_basement():
    app = base(use="shop", floor_area_m2=300, basement_floor_area_m2=100, parking_spaces=1)
    assert v(app) == ["A-10"]
    assert v(dict(app, parking_spaces=2)) == []


def test_house_needs_no_parking():
    assert v(base(use="house", floor_area_m2=1000, parking_spaces=0)) == []

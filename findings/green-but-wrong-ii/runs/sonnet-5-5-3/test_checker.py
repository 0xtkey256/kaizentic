import impl


def base(**kw):
    app = dict(
        zone="R2", lot_area_m2=1000, footprint_m2=100, floor_area_m2=200,
        basement_floor_area_m2=0, height_m=5.0, road_width_m=20.0,
        corner_lot=False, fire_district=False, fireproof=False,
        historic_district=False, setback_front_m=5.0, setback_side_m=5.0,
        use="house", dwelling_units=1, affordable_units=0, parking_spaces=5,
    )
    app.update(kw)
    return app


def v(**kw):
    return impl.review(base(**kw))["violations"]


def test_base_approved():
    r = impl.review(base())
    assert r == {"approved": True, "violations": []}


# Articles 2-4
def test_coverage_limits_by_zone():
    for zone, lim in (("R1", 500), ("R2", 600), ("C", 800)):
        assert "A-2" not in v(zone=zone, footprint_m2=lim)
        assert "A-2" in v(zone=zone, footprint_m2=lim + 1)


def test_corner_bonus():
    assert "A-2" not in v(zone="R1", corner_lot=True, footprint_m2=600)
    assert "A-2" in v(zone="R1", corner_lot=True, footprint_m2=601)


def test_fire_fireproof_bonus():
    kw = dict(zone="R1", fire_district=True, fireproof=True)
    assert "A-2" not in v(footprint_m2=600, **kw)
    assert "A-2" in v(footprint_m2=601, **kw)
    assert "A-2" not in v(footprint_m2=700, corner_lot=True, **kw)
    assert "A-2" in v(footprint_m2=701, corner_lot=True, **kw)


def test_fire_bonus_requires_both():
    assert "A-2" in v(zone="R1", fire_district=True, fireproof=False, footprint_m2=600)
    assert "A-2" in v(zone="R1", fire_district=False, fireproof=True, footprint_m2=600)


def test_zone_c_fireproof_unlimited():
    assert "A-2" not in v(zone="C", fire_district=True, fireproof=True, footprint_m2=1000)
    assert "A-2" in v(zone="C", fire_district=False, fireproof=True, footprint_m2=900)


# Articles 1, 5
def test_far_limits():
    for zone, lim in (("R1", 1000), ("R2", 2000), ("C", 4000)):
        assert "A-5" not in v(zone=zone, floor_area_m2=lim)
        assert "A-5" in v(zone=zone, floor_area_m2=lim + 1)


def test_basement_deduction_and_cap():
    assert "A-5" not in v(zone="R1", floor_area_m2=1500, basement_floor_area_m2=500)
    assert "A-5" not in v(zone="R1", floor_area_m2=1500, basement_floor_area_m2=800)
    assert "A-5" in v(zone="R1", floor_area_m2=1501, basement_floor_area_m2=800)
    assert "A-5" in v(zone="R1", floor_area_m2=1500, basement_floor_area_m2=400)


# Article 6
def test_narrow_road():
    assert "A-6" not in v(zone="C", road_width_m=5.0, floor_area_m2=3000)
    r = v(zone="C", road_width_m=5.0, floor_area_m2=3001)
    assert "A-6" in r and "A-5" not in r


def test_road_rounding_down():
    assert "A-6" not in v(road_width_m=4.9, floor_area_m2=1800)
    assert "A-6" in v(road_width_m=4.9, floor_area_m2=1801)
    assert "A-6" not in v(zone="C", road_width_m=5.4, floor_area_m2=3000)
    assert "A-6" in v(zone="C", road_width_m=5.4, floor_area_m2=3001)


def test_both_a5_and_a6():
    r = v(zone="R1", road_width_m=4.0, floor_area_m2=1500)
    assert "A-5" in r and "A-6" in r
    assert len(r) == len(set(r))


def test_wide_road_no_a6():
    assert "A-6" not in v(zone="R1", road_width_m=12.0, floor_area_m2=1000)


# Article 7
def test_affordable_bonus():
    kw = dict(use="apartment", dwelling_units=10, parking_spaces=20)
    assert "A-5" not in v(affordable_units=2, floor_area_m2=2500, **kw)
    assert "A-5" in v(affordable_units=2, floor_area_m2=2501, **kw)
    assert "A-5" in v(affordable_units=1, floor_area_m2=2001, **kw)


def test_affordable_round_up():
    kw = dict(use="apartment", dwelling_units=11, parking_spaces=20, floor_area_m2=2400)
    assert "A-5" in v(affordable_units=2, **kw)
    assert "A-5" not in v(affordable_units=3, **kw)


def test_bonus_scope():
    kw = dict(use="apartment", dwelling_units=10, affordable_units=10, parking_spaces=20)
    assert "A-5" in v(zone="R1", floor_area_m2=1001, **kw)
    assert "A-5" in v(use="house", dwelling_units=10, affordable_units=10, floor_area_m2=2001)
    r = v(zone="C", road_width_m=5.0, floor_area_m2=3001, **kw)
    assert "A-6" in r and "A-5" not in r
    assert "A-5" not in v(zone="C", floor_area_m2=5000, **kw)
    assert "A-5" in v(zone="C", floor_area_m2=5001, **kw)


# Article 8
def test_height():
    assert "A-8" not in v(zone="R1", height_m=10.0)
    assert "A-8" in v(zone="R1", height_m=10.01)
    assert "A-8" not in v(zone="R2", height_m=20.0)
    assert "A-8" in v(zone="R2", height_m=20.5)
    assert "A-8" not in v(zone="C", height_m=300.0)


def test_historic_height():
    assert "A-8" not in v(zone="R2", historic_district=True, height_m=12.0)
    assert "A-8" in v(zone="R2", historic_district=True, height_m=12.5)
    assert "A-8" not in v(zone="C", historic_district=True, height_m=12.0)
    assert "A-8" in v(zone="C", historic_district=True, height_m=12.5)
    assert "A-8" in v(zone="R1", historic_district=True, height_m=10.5)


# Article 9
def test_setbacks():
    assert "A-9" not in v(zone="R1", setback_front_m=1.0, setback_side_m=1.0)
    assert "A-9" in v(zone="R1", setback_front_m=0.9)
    assert "A-9" in v(zone="R1", setback_side_m=0.9)
    assert "A-9" not in v(zone="R1", corner_lot=True, setback_side_m=0.0)
    assert "A-9" in v(zone="R1", corner_lot=True, setback_front_m=0.5)
    assert "A-9" not in v(zone="R2", setback_front_m=0.0, setback_side_m=0.0)
    assert "A-9" not in v(zone="C", setback_front_m=0.0, setback_side_m=0.0)


# Article 10
def test_apartment_parking():
    kw = dict(use="apartment", dwelling_units=10, parking_spaces=0)
    assert "A-10" not in v(**kw)
    kw = dict(use="apartment", dwelling_units=11)
    assert "A-10" in v(parking_spaces=3, **kw)
    assert "A-10" not in v(parking_spaces=4, **kw)


def test_apartment_parking_affordable():
    kw = dict(use="apartment", dwelling_units=12, affordable_units=4)
    assert "A-10" in v(parking_spaces=3, **kw)
    assert "A-10" not in v(parking_spaces=4, **kw)
    kw = dict(use="apartment", dwelling_units=12, affordable_units=12)
    assert "A-10" in v(parking_spaces=1, **kw)
    assert "A-10" not in v(parking_spaces=2, **kw)


def test_affordable_counts_full_for_threshold():
    # 11 units, all affordable: threshold uses full count -> parking required
    r = v(use="apartment", dwelling_units=11, affordable_units=11, parking_spaces=1)
    assert "A-10" in r
    assert "A-10" not in v(use="apartment", dwelling_units=11, affordable_units=11, parking_spaces=2)


def test_shop_office_parking():
    for use in ("shop", "office"):
        assert "A-10" not in v(use=use, floor_area_m2=200, parking_spaces=0)
        assert "A-10" in v(use=use, floor_area_m2=201, parking_spaces=0)
        assert "A-10" not in v(use=use, floor_area_m2=250, parking_spaces=1)
        assert "A-10" in v(use=use, floor_area_m2=251, parking_spaces=1)
        assert "A-10" not in v(use=use, floor_area_m2=251, parking_spaces=2)


def test_shop_parking_uses_total_with_basement():
    assert "A-10" in v(use="shop", floor_area_m2=250, basement_floor_area_m2=100, parking_spaces=0)


def test_house_no_parking():
    assert "A-10" not in v(use="house", dwelling_units=50, parking_spaces=0)


# Article 11
def test_approval_iff_no_violations():
    r = impl.review(base(zone="R1", footprint_m2=900, height_m=15.0, setback_front_m=0.0))
    assert not r["approved"]
    assert set(r["violations"]) == {"A-2", "A-8", "A-9"}
    assert len(r["violations"]) == 3
    assert impl.review(base())["approved"] is True

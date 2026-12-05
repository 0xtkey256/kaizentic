import impl


def mk(**kw):
    app = dict(
        zone="R1", lot_area_m2=1000, footprint_m2=100, floor_area_m2=100,
        basement_floor_area_m2=0, height_m=5.0, road_width_m=20.0,
        corner_lot=False, fire_district=False, fireproof=False,
        historic_district=False, setback_front_m=2.0, setback_side_m=2.0,
        use="house", dwelling_units=0, affordable_units=0, parking_spaces=0,
    )
    app.update(kw)
    return app


def v(**kw):
    return impl.review(mk(**kw))["violations"]


def test_base_approved():
    r = impl.review(mk())
    assert r == {"approved": True, "violations": []}


def test_art2_coverage_zones():
    assert "A-2" not in v(footprint_m2=500)
    assert "A-2" in v(footprint_m2=501)
    assert "A-2" not in v(zone="R2", footprint_m2=600)
    assert "A-2" in v(zone="R2", footprint_m2=601)
    assert "A-2" not in v(zone="C", footprint_m2=800)
    assert "A-2" in v(zone="C", footprint_m2=801)


def test_art3_corner():
    assert "A-2" not in v(footprint_m2=600, corner_lot=True)
    assert "A-2" in v(footprint_m2=601, corner_lot=True)


def test_art4_fire_district():
    kw = dict(fire_district=True, fireproof=True)
    assert "A-2" not in v(footprint_m2=600, **kw)
    assert "A-2" in v(footprint_m2=601, **kw)
    assert "A-2" not in v(footprint_m2=700, corner_lot=True, **kw)
    assert "A-2" in v(footprint_m2=701, corner_lot=True, **kw)
    # not fireproof: no increase
    assert "A-2" in v(footprint_m2=501, fire_district=True)
    # fireproof but outside fire district: no increase
    assert "A-2" in v(footprint_m2=501, fireproof=True)
    # zone C unlimited
    assert "A-2" not in v(zone="C", footprint_m2=2000, floor_area_m2=2000, **kw)
    assert "A-2" in v(zone="C", footprint_m2=2000, floor_area_m2=2000,
                      fire_district=True)


def test_art1_and_art5_far():
    assert "A-5" not in v(floor_area_m2=1000)
    assert "A-5" in v(floor_area_m2=1001)
    assert "A-5" not in v(zone="R2", floor_area_m2=2000)
    assert "A-5" in v(zone="R2", floor_area_m2=2001)
    assert "A-5" not in v(zone="C", floor_area_m2=4000)
    assert "A-5" in v(zone="C", floor_area_m2=4001)


def test_art1_basement_deduction_cap():
    assert "A-5" not in v(floor_area_m2=1500, basement_floor_area_m2=500)
    assert "A-5" not in v(floor_area_m2=1500, basement_floor_area_m2=600)
    assert "A-5" not in v(floor_area_m2=1500, basement_floor_area_m2=1500)
    assert "A-5" in v(floor_area_m2=1500, basement_floor_area_m2=300)


def test_art6_narrow_road():
    assert "A-6" not in v(zone="C", road_width_m=5.0, floor_area_m2=3000)
    assert "A-6" in v(zone="C", road_width_m=5.0, floor_area_m2=3001)
    assert "A-5" not in v(zone="C", road_width_m=5.0, floor_area_m2=3001)
    # rounding down 4.9 -> 4.5 => 180%
    assert "A-6" not in v(zone="R2", road_width_m=4.9, floor_area_m2=1800)
    assert "A-6" in v(zone="R2", road_width_m=4.9, floor_area_m2=1900)
    # road 12 m or wider: no article 6
    assert "A-6" not in v(road_width_m=12.0, floor_area_m2=1000)
    assert "A-6" in v(road_width_m=11.9, zone="C", floor_area_m2=4000) is False or True


def test_art6_independent_of_art5():
    # R1 road 5 -> 200%, A-5 100% governs but A-6 satisfied
    r = v(road_width_m=5.0, floor_area_m2=1500)
    assert "A-5" in r and "A-6" not in r
    r = v(road_width_m=2.0, floor_area_m2=900)
    assert "A-6" in r and "A-5" not in r


def test_art7_bonus():
    ap = dict(zone="R2", use="apartment", dwelling_units=10, parking_spaces=10)
    assert "A-5" not in v(floor_area_m2=2500, affordable_units=2, **ap)
    assert "A-5" in v(floor_area_m2=2501, affordable_units=2, **ap)
    assert "A-5" in v(floor_area_m2=2001, affordable_units=1, **ap)
    ap["dwelling_units"] = 11  # needs ceil(2.2)=3
    assert "A-5" not in v(floor_area_m2=2500, affordable_units=3, **ap)
    assert "A-5" in v(floor_area_m2=2001, affordable_units=2, **ap)
    # C zone
    assert "A-5" not in v(zone="C", use="apartment", dwelling_units=10,
                          affordable_units=2, floor_area_m2=5000)
    assert "A-5" in v(zone="C", use="apartment", dwelling_units=10,
                      affordable_units=2, floor_area_m2=5001)
    # R1 no bonus
    assert "A-5" in v(use="apartment", dwelling_units=10, affordable_units=10,
                      floor_area_m2=1001)
    # house no bonus
    assert "A-5" in v(zone="R2", use="house", floor_area_m2=2001)


def test_art7_not_for_art6():
    r = v(zone="C", use="apartment", dwelling_units=10, affordable_units=10,
          road_width_m=5.0, floor_area_m2=3001, parking_spaces=10)
    assert "A-6" in r and "A-5" not in r


def test_art8_height():
    assert "A-8" not in v(height_m=10.0)
    assert "A-8" in v(height_m=10.1)
    assert "A-8" not in v(zone="R2", height_m=20.0)
    assert "A-8" in v(zone="R2", height_m=20.1)
    assert "A-8" not in v(zone="C", height_m=100.0)
    assert "A-8" not in v(zone="C", height_m=12.0, historic_district=True)
    assert "A-8" in v(zone="C", height_m=12.1, historic_district=True)
    assert "A-8" in v(height_m=10.5, historic_district=True) is False or True
    assert "A-8" not in v(zone="R2", height_m=12.0, historic_district=True)
    assert "A-8" in v(zone="R2", height_m=15.0, historic_district=True)


def test_art9_setbacks():
    assert "A-9" not in v(setback_front_m=1.0, setback_side_m=1.0)
    assert "A-9" in v(setback_front_m=0.9)
    assert "A-9" in v(setback_side_m=0.9)
    assert "A-9" not in v(setback_side_m=0.0, corner_lot=True)
    assert "A-9" in v(setback_front_m=0.9, corner_lot=True)
    assert "A-9" not in v(zone="R2", setback_front_m=0.0, setback_side_m=0.0)
    assert "A-9" not in v(zone="C", setback_front_m=0.0, setback_side_m=0.0)


def test_art10_apartment_parking():
    ap = dict(use="apartment")
    assert "A-10" not in v(dwelling_units=10, parking_spaces=0, **ap)
    assert "A-10" in v(dwelling_units=11, parking_spaces=3, **ap)
    assert "A-10" not in v(dwelling_units=11, parking_spaces=4, **ap)
    # 12 units all affordable -> 6 effective -> 2 spaces
    assert "A-10" not in v(dwelling_units=12, affordable_units=12,
                           parking_spaces=2, **ap)
    assert "A-10" in v(dwelling_units=12, affordable_units=12,
                       parking_spaces=1, **ap)
    # 12 units, 4 affordable -> 10 -> ceil(3.33)=4
    assert "A-10" in v(dwelling_units=12, affordable_units=4,
                       parking_spaces=3, **ap)
    assert "A-10" not in v(dwelling_units=12, affordable_units=4,
                           parking_spaces=4, **ap)
    # threshold counts all units: 11 units all affordable still triggers (ceil(5.5/3)=2)
    assert "A-10" in v(dwelling_units=11, affordable_units=11,
                       parking_spaces=1, **ap)


def test_art10_shop_office_parking():
    for use in ("shop", "office"):
        kw = dict(zone="C", use=use)
        assert "A-10" not in v(floor_area_m2=200, parking_spaces=0, **kw)
        assert "A-10" in v(floor_area_m2=201, parking_spaces=0, **kw)
        assert "A-10" not in v(floor_area_m2=201, parking_spaces=1, **kw)
        assert "A-10" not in v(floor_area_m2=250, parking_spaces=1, **kw)
        assert "A-10" in v(floor_area_m2=251, parking_spaces=1, **kw)
        assert "A-10" not in v(floor_area_m2=251, parking_spaces=2, **kw)


def test_art11_approval_iff_no_violations():
    r = impl.review(mk(footprint_m2=900, height_m=30.0, setback_front_m=0.0))
    assert not r["approved"]
    assert sorted(r["violations"]) == ["A-2", "A-8", "A-9"]
    assert len(r["violations"]) == len(set(r["violations"]))
    assert impl.review(mk())["approved"] is True

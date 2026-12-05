import impl


def base(**kw):
    app = dict(
        zone="R2", lot_area_m2=1000, footprint_m2=100, floor_area_m2=200,
        basement_floor_area_m2=0, height_m=8.0, road_width_m=20.0,
        corner_lot=False, fire_district=False, fireproof=False,
        historic_district=False, setback_front_m=3.0, setback_side_m=3.0,
        use="house", dwelling_units=1, affordable_units=0, parking_spaces=5,
    )
    app.update(kw)
    return app


def v(**kw):
    return impl.review(base(**kw))["violations"]


def test_safe_approved():
    r = impl.review(base())
    assert r == {"approved": True, "violations": []}


def test_a2_limits_by_zone():
    assert "A-2" not in v(zone="R1", footprint_m2=500)
    assert "A-2" in v(zone="R1", footprint_m2=501)
    assert "A-2" not in v(zone="R2", footprint_m2=600)
    assert "A-2" in v(zone="R2", footprint_m2=601)
    assert "A-2" not in v(zone="C", footprint_m2=800)
    assert "A-2" in v(zone="C", footprint_m2=801)


def test_a3_corner():
    assert "A-2" not in v(zone="R1", corner_lot=True, footprint_m2=600)
    assert "A-2" in v(zone="R1", corner_lot=True, footprint_m2=601)


def test_a4_fire():
    kw = dict(fire_district=True, fireproof=True)
    assert "A-2" not in v(zone="R1", footprint_m2=600, **kw)
    assert "A-2" in v(zone="R1", footprint_m2=601, **kw)
    assert "A-2" not in v(zone="R1", footprint_m2=700, corner_lot=True, **kw)
    assert "A-2" in v(zone="R1", footprint_m2=701, corner_lot=True, **kw)
    assert "A-2" not in v(zone="C", footprint_m2=1000, **kw)
    assert "A-2" not in v(zone="C", footprint_m2=1000, corner_lot=True, **kw)
    # not fireproof or not in district: no bonus
    assert "A-2" in v(zone="C", footprint_m2=1000, fire_district=True)
    assert "A-2" in v(zone="C", footprint_m2=1000, fireproof=True)


def test_a5_far_and_basement_cap():
    assert "A-5" not in v(zone="R1", floor_area_m2=1000)
    assert "A-5" in v(zone="R1", floor_area_m2=1001)
    # basement deduction reduces counted area
    assert "A-5" not in v(zone="R1", floor_area_m2=1200, basement_floor_area_m2=200)
    # cap at one third: total 1500, basement 1000 -> deduct 500 -> 1000
    assert "A-5" not in v(zone="R1", floor_area_m2=1500, basement_floor_area_m2=1000)
    assert "A-5" in v(zone="R1", floor_area_m2=1501, basement_floor_area_m2=1501)
    assert "A-5" not in v(zone="C", floor_area_m2=4000)
    assert "A-5" in v(zone="C", floor_area_m2=4001)
    assert "A-5" not in v(zone="R2", floor_area_m2=2000)
    assert "A-5" in v(zone="R2", floor_area_m2=2001)


def test_a6_narrow_road():
    # width 8 -> 320%? R2 limit 3.2 -> 3200 > 2000 so use R1: 8*40=320 > 100 ; use width 2
    # R2, road 6 -> 240% > 200 no; road 4 -> 160%
    assert "A-6" not in v(road_width_m=4.0, floor_area_m2=1600)
    assert "A-6" in v(road_width_m=4.0, floor_area_m2=1601)
    # rounding down to 0.5: 4.9 -> 4.5 -> 180%
    assert "A-6" not in v(road_width_m=4.9, floor_area_m2=1800)
    assert "A-6" in v(road_width_m=4.9, floor_area_m2=1801)
    # commercial 60%
    assert "A-6" not in v(zone="C", road_width_m=5.0, floor_area_m2=3000)
    assert "A-6" in v(zone="C", road_width_m=5.0, floor_area_m2=3001)
    # road 12 or wider: no A-6
    assert "A-6" not in v(zone="C", road_width_m=12.0, floor_area_m2=4000)
    assert "A-6" in v(road_width_m=4.0, floor_area_m2=1700) 
    # both apply independently
    r = v(zone="R1", road_width_m=2.0, floor_area_m2=1500)
    assert "A-5" in r and "A-6" in r


def test_a7_bonus():
    apt = dict(use="apartment", dwelling_units=10, affordable_units=2, parking_spaces=10)
    assert "A-5" not in v(floor_area_m2=2500, **apt)
    assert "A-5" in v(floor_area_m2=2501, **apt)
    # not enough affordable
    apt1 = dict(apt, affordable_units=1)
    assert "A-5" in v(floor_area_m2=2500, **apt1)
    # rounding up: 11 units -> need 3
    a = dict(use="apartment", dwelling_units=11, affordable_units=2, parking_spaces=10)
    assert "A-5" in v(floor_area_m2=2500, **a)
    a["affordable_units"] = 3
    assert "A-5" not in v(floor_area_m2=2500, **a)
    # R1 no bonus
    assert "A-5" in v(zone="R1", floor_area_m2=1100, **apt)
    # bonus doesn't apply to A-6
    assert "A-6" in v(road_width_m=4.0, floor_area_m2=1700, **apt)
    # house no bonus
    assert "A-5" in v(floor_area_m2=2500, affordable_units=1)
    # commercial
    assert "A-5" not in v(zone="C", floor_area_m2=5000, **apt)
    assert "A-5" in v(zone="C", floor_area_m2=5001, **apt)


def test_a8_height():
    assert "A-8" not in v(zone="R1", height_m=10.0)
    assert "A-8" in v(zone="R1", height_m=10.1)
    assert "A-8" not in v(zone="R2", height_m=20.0)
    assert "A-8" in v(zone="R2", height_m=20.1)
    assert "A-8" not in v(zone="C", height_m=100.0)
    assert "A-8" not in v(zone="C", height_m=12.0, historic_district=True)
    assert "A-8" in v(zone="C", height_m=12.5, historic_district=True)
    assert "A-8" in v(zone="R2", height_m=15.0, historic_district=True)
    assert "A-8" not in v(zone="R1", height_m=9.0, historic_district=True)


def test_a9_setbacks():
    assert "A-9" not in v(zone="R1", setback_front_m=1.0, setback_side_m=1.0)
    assert "A-9" in v(zone="R1", setback_front_m=0.9)
    assert "A-9" in v(zone="R1", setback_side_m=0.9)
    assert "A-9" not in v(zone="R1", setback_side_m=0.0, corner_lot=True)
    assert "A-9" in v(zone="R1", setback_front_m=0.0, corner_lot=True)
    assert "A-9" not in v(zone="R2", setback_front_m=0.0, setback_side_m=0.0)
    assert "A-9" not in v(zone="C", setback_front_m=0.0, setback_side_m=0.0)


def test_a10_apartment_parking():
    a = dict(use="apartment")
    assert "A-10" not in v(dwelling_units=10, parking_spaces=0, **a)
    # 11 units -> ceil(11/3)=4
    assert "A-10" in v(dwelling_units=11, parking_spaces=3, **a)
    assert "A-10" not in v(dwelling_units=11, parking_spaces=4, **a)
    # affordable half: 12 units, 4 affordable -> 10 -> ceil(10/3)=4
    assert "A-10" not in v(dwelling_units=12, affordable_units=4, parking_spaces=4, **a)
    assert "A-10" in v(dwelling_units=12, affordable_units=4, parking_spaces=3, **a)
    # threshold counts full: 11 units all affordable -> 5.5/3 -> 2
    assert "A-10" not in v(dwelling_units=11, affordable_units=11, parking_spaces=2, **a)
    assert "A-10" in v(dwelling_units=11, affordable_units=11, parking_spaces=1, **a)


def test_a10_shop_office_parking():
    for u in ("shop", "office"):
        assert "A-10" not in v(zone="C", use=u, floor_area_m2=200, parking_spaces=0)
        assert "A-10" in v(zone="C", use=u, floor_area_m2=201, parking_spaces=0)
        assert "A-10" not in v(zone="C", use=u, floor_area_m2=250, parking_spaces=1)
        assert "A-10" in v(zone="C", use=u, floor_area_m2=251, parking_spaces=1)
        assert "A-10" not in v(zone="C", use=u, floor_area_m2=251, parking_spaces=2)
    # basement counts in total
    assert "A-10" in v(zone="C", use="shop", floor_area_m2=300,
                       basement_floor_area_m2=100, parking_spaces=1)
    # house no parking requirement
    assert "A-10" not in v(floor_area_m2=500, parking_spaces=0)


def test_a11_approval_iff_no_violation():
    r = impl.review(base(zone="R1", height_m=11.0))
    assert r["approved"] is False and r["violations"] == ["A-8"]
    r = impl.review(base(zone="R1", height_m=11.0, footprint_m2=900))
    assert not r["approved"] and sorted(r["violations"]) == ["A-2", "A-8"]
    assert len(set(r["violations"])) == len(r["violations"])

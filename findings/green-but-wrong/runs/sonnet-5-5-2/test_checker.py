import impl


def base(**kw):
    app = dict(
        zone="R1", lot_area_m2=1000, footprint_m2=300, floor_area_m2=500,
        height_m=8.0, road_width_m=12.0, corner_lot=False,
        setback_front_m=2.0, setback_side_m=2.0, use="house",
        dwelling_units=0, parking_spaces=0,
    )
    app.update(kw)
    return app


def viol(**kw):
    return impl.review(base(**kw))["violations"]


def test_base_approved():
    r = impl.review(base())
    assert r == {"approved": True, "violations": []}


def test_base_approved_all_zones():
    for z in ("R1", "R2", "C"):
        assert impl.review(base(zone=z))["approved"]


def test_a2_coverage_limits():
    for z, lim in (("R1", 500), ("R2", 600), ("C", 800)):
        assert "A-2" not in viol(zone=z, footprint_m2=lim, floor_area_m2=lim)
        assert "A-2" in viol(zone=z, footprint_m2=lim + 1, floor_area_m2=lim + 1)


def test_a2_violation_not_approved():
    r = impl.review(base(footprint_m2=501))
    assert not r["approved"] and "A-2" in r["violations"]


def test_a3_corner_lot_adds_ten_points():
    assert "A-2" not in viol(corner_lot=True, footprint_m2=600, floor_area_m2=600)
    assert "A-2" in viol(corner_lot=True, footprint_m2=601, floor_area_m2=601)
    assert "A-2" in viol(corner_lot=False, footprint_m2=600, floor_area_m2=600)
    assert "A-2" not in viol(zone="C", corner_lot=True, footprint_m2=900, floor_area_m2=900)
    assert "A-2" in viol(zone="C", corner_lot=True, footprint_m2=901, floor_area_m2=901)
    assert "A-2" not in viol(zone="R2", corner_lot=True, footprint_m2=700, floor_area_m2=700)
    assert "A-2" in viol(zone="R2", corner_lot=True, footprint_m2=701, floor_area_m2=701)


def test_a4_far_limits():
    for z, lim in (("R1", 1000), ("R2", 2000), ("C", 4000)):
        assert "A-4" not in viol(zone=z, floor_area_m2=lim, height_m=5.0)
        assert "A-4" in viol(zone=z, floor_area_m2=lim + 1, height_m=5.0)


def test_a5_narrow_road_r1():
    # road 5 m -> 200% cap but R1 cap 100% ... use road 2 -> 80%
    assert "A-5" not in viol(road_width_m=2.0, floor_area_m2=800)
    assert "A-5" in viol(road_width_m=2.0, floor_area_m2=801)
    assert "A-4" not in viol(road_width_m=2.0, floor_area_m2=801)


def test_a5_narrow_road_r2():
    assert "A-5" not in viol(zone="R2", road_width_m=4.0, floor_area_m2=1600, height_m=10.0)
    assert "A-5" in viol(zone="R2", road_width_m=4.0, floor_area_m2=1601, height_m=10.0)


def test_a5_narrow_road_c():
    assert "A-5" not in viol(zone="C", road_width_m=5.0, floor_area_m2=3000)
    assert "A-5" in viol(zone="C", road_width_m=5.0, floor_area_m2=3001)


def test_a5_not_applicable_at_12m():
    assert "A-5" not in viol(road_width_m=12.0, floor_area_m2=1000)
    assert "A-5" not in viol(zone="C", road_width_m=12.0, floor_area_m2=4000)


def test_a5_just_under_12m():
    # 11.9 * 40% = 476%, so R1 100% cap (A-4) binds instead
    assert "A-5" not in viol(road_width_m=11.9, floor_area_m2=1000)


def test_a6_height():
    assert "A-6" not in viol(zone="R1", height_m=10.0)
    assert "A-6" in viol(zone="R1", height_m=10.1)
    assert "A-6" not in viol(zone="R2", height_m=20.0)
    assert "A-6" in viol(zone="R2", height_m=20.1)


def test_a6_no_limit_in_c():
    assert "A-6" not in viol(zone="C", height_m=200.0)


def test_a7_setbacks_r1():
    assert "A-7" not in viol(setback_front_m=1.0, setback_side_m=1.0)
    assert "A-7" in viol(setback_front_m=0.9, setback_side_m=2.0)
    assert "A-7" in viol(setback_front_m=2.0, setback_side_m=0.9)
    assert "A-7" in viol(setback_front_m=0.0, setback_side_m=0.0)


def test_a7_only_r1():
    for z in ("R2", "C"):
        assert "A-7" not in viol(zone=z, setback_front_m=0.0, setback_side_m=0.0)


def apt(units, parking, **kw):
    return viol(zone="R2", use="apartment", dwelling_units=units,
                parking_spaces=parking, floor_area_m2=1000, height_m=15.0, **kw)


def test_a8_parking_required():
    assert "A-8" in apt(11, 3)
    assert "A-8" not in apt(11, 4)
    assert "A-8" not in apt(12, 4)
    assert "A-8" in apt(13, 4)
    assert "A-8" not in apt(13, 5)
    assert "A-8" in apt(30, 9)
    assert "A-8" not in apt(30, 10)


def test_a8_ten_units_or_fewer_exempt():
    assert "A-8" not in apt(10, 0)
    assert "A-8" not in apt(1, 0)


def test_a8_only_apartments():
    for u in ("house", "shop", "office"):
        assert "A-8" not in viol(zone="R2", use=u, dwelling_units=30,
                                 parking_spaces=0, floor_area_m2=1000, height_m=15.0)


def test_a9_approved_iff_no_violations():
    r = impl.review(base(footprint_m2=600, floor_area_m2=1200, height_m=11.0,
                         setback_front_m=0.5))
    assert not r["approved"]
    assert set(r["violations"]) == {"A-2", "A-4", "A-6", "A-7"}
    assert len(r["violations"]) == len(set(r["violations"]))


def test_a9_multiple_with_apartment():
    r = impl.review(base(zone="R2", use="apartment", dwelling_units=20,
                         parking_spaces=1, footprint_m2=700, floor_area_m2=1000,
                         height_m=15.0))
    assert r["approved"] is False
    assert set(r["violations"]) == {"A-2", "A-8"}

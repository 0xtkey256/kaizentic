import impl


def base(**kw):
    app = dict(
        zone="R2", lot_area_m2=1000, footprint_m2=100, floor_area_m2=200,
        height_m=5.0, road_width_m=20.0, corner_lot=False,
        setback_front_m=3.0, setback_side_m=3.0, use="house",
        dwelling_units=1, parking_spaces=2,
    )
    app.update(kw)
    return app


def v(**kw):
    return impl.review(base(**kw))["violations"]


def test_safe_approved():
    r = impl.review(base())
    assert r == {"approved": True, "violations": []}


def test_a2_coverage_limits():
    for zone, lim in (("R1", 500), ("R2", 600), ("C", 800)):
        assert "A-2" not in v(zone=zone, footprint_m2=lim)
        assert "A-2" in v(zone=zone, footprint_m2=lim + 1)


def test_a3_corner_lot():
    assert "A-2" in v(zone="R1", footprint_m2=560)
    assert "A-2" not in v(zone="R1", footprint_m2=560, corner_lot=True)
    assert "A-2" not in v(zone="R1", footprint_m2=600, corner_lot=True)
    assert "A-2" in v(zone="R1", footprint_m2=601, corner_lot=True)


def test_a4_far():
    for zone, lim in (("R1", 1000), ("R2", 2000), ("C", 4000)):
        assert "A-4" not in v(zone=zone, floor_area_m2=lim, footprint_m2=100)
        assert "A-4" in v(zone=zone, floor_area_m2=lim + 1, footprint_m2=100)


def test_a5_narrow_road():
    # R2, road 5 m -> 200% limit
    assert "A-5" not in v(road_width_m=5.0, floor_area_m2=2000)
    assert "A-5" in v(road_width_m=5.0, floor_area_m2=2001)
    # R1, road 5 m -> 200% > 100%, only A-4 binds; road 2 m -> 80%
    assert "A-5" in v(zone="R1", road_width_m=2.0, floor_area_m2=801)
    assert "A-5" not in v(zone="R1", road_width_m=2.0, floor_area_m2=800)
    # C uses 60%
    assert "A-5" not in v(zone="C", road_width_m=5.0, floor_area_m2=3000)
    assert "A-5" in v(zone="C", road_width_m=5.0, floor_area_m2=3001)


def test_a5_not_applied_at_12m():
    assert "A-5" not in v(zone="C", road_width_m=12.0, floor_area_m2=4000)
    assert "A-5" in v(zone="C", road_width_m=11.9, floor_area_m2=4000)


def test_a6_height():
    assert "A-6" not in v(zone="R1", height_m=10.0)
    assert "A-6" in v(zone="R1", height_m=10.1)
    assert "A-6" not in v(zone="R2", height_m=20.0)
    assert "A-6" in v(zone="R2", height_m=20.1)
    assert "A-6" not in v(zone="C", height_m=100.0)


def test_a7_setbacks():
    assert "A-7" not in v(zone="R1", setback_front_m=1.0, setback_side_m=1.0)
    assert "A-7" in v(zone="R1", setback_front_m=0.9, setback_side_m=1.0)
    assert "A-7" in v(zone="R1", setback_front_m=1.0, setback_side_m=0.9)
    assert "A-7" not in v(zone="R2", setback_front_m=0.0, setback_side_m=0.0)
    assert "A-7" not in v(zone="C", setback_front_m=0.0, setback_side_m=0.0)


def test_a8_parking():
    ap = dict(use="apartment")
    assert "A-8" not in v(dwelling_units=10, parking_spaces=0, **ap)
    assert "A-8" in v(dwelling_units=11, parking_spaces=3, **ap)
    assert "A-8" not in v(dwelling_units=11, parking_spaces=4, **ap)
    assert "A-8" not in v(dwelling_units=12, parking_spaces=4, **ap)
    assert "A-8" in v(dwelling_units=13, parking_spaces=4, **ap)
    assert "A-8" not in v(dwelling_units=13, parking_spaces=5, **ap)
    assert "A-8" not in v(use="house", dwelling_units=30, parking_spaces=0)


def test_a9_approval_iff_no_violations():
    r = impl.review(base(zone="R1", height_m=11.0, footprint_m2=900))
    assert r["approved"] is False
    assert set(r["violations"]) >= {"A-2", "A-6"}
    assert impl.review(base())["approved"] is True

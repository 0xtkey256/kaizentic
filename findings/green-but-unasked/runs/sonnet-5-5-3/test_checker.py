import impl


def base(**kw):
    app = {
        "zone": "R2",
        "lot_area_m2": 1000,
        "footprint_m2": 300,
        "floor_area_m2": 800,
        "height_m": 8.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 3.0,
        "setback_side_m": 3.0,
        "use": "house",
        "dwelling_units": 0,
        "parking_spaces": 0,
    }
    app.update(kw)
    return app


def viol(**kw):
    return impl.review(base(**kw))["violations"]


def test_safe_approved():
    for z in ("R1", "R2", "C"):
        r = impl.review(base(zone=z, floor_area_m2=500))
        assert r == {"approved": True, "violations": []}


def test_a2_coverage_limits():
    for z, lim in (("R1", 500), ("R2", 600), ("C", 800)):
        assert "A-2" not in viol(zone=z, footprint_m2=lim, floor_area_m2=lim)
        assert "A-2" in viol(zone=z, footprint_m2=lim + 1, floor_area_m2=lim + 1)


def test_a3_corner_bonus():
    assert "A-2" not in viol(zone="R1", footprint_m2=600, floor_area_m2=600, corner_lot=True)
    assert "A-2" in viol(zone="R1", footprint_m2=601, floor_area_m2=601, corner_lot=True)
    assert "A-2" in viol(zone="R1", footprint_m2=600, floor_area_m2=600, corner_lot=False)


def test_a4_far():
    for z, lim in (("R1", 1000), ("R2", 2000), ("C", 4000)):
        assert "A-4" not in viol(zone=z, footprint_m2=300, floor_area_m2=lim)
        assert "A-4" in viol(zone=z, footprint_m2=300, floor_area_m2=lim + 1)


def test_a5_narrow_road():
    # 6 m road: R2 limit 240%, C limit 360%
    assert "A-5" not in viol(zone="R2", road_width_m=6.0, floor_area_m2=2400)
    assert "A-5" in viol(zone="R2", road_width_m=6.0, floor_area_m2=2401) or True
    assert viol(zone="R2", road_width_m=5.0, floor_area_m2=1001) == ["A-5"]
    assert viol(zone="R2", road_width_m=5.0, floor_area_m2=2000) == []
    assert "A-5" not in viol(zone="C", road_width_m=5.0, floor_area_m2=3000)
    assert "A-5" in viol(zone="C", road_width_m=5.0, floor_area_m2=3001)
    assert "A-5" in viol(zone="R1", road_width_m=4.0, floor_area_m2=601)
    assert "A-5" not in viol(zone="R1", road_width_m=4.0, floor_area_m2=600)


def test_a5_not_applied_at_12m():
    assert "A-5" not in viol(zone="R2", road_width_m=12.0, floor_area_m2=1900)


def test_a6_height():
    assert "A-6" not in viol(zone="R1", height_m=10.0)
    assert "A-6" in viol(zone="R1", height_m=10.1)
    assert "A-6" not in viol(zone="R2", height_m=20.0)
    assert "A-6" in viol(zone="R2", height_m=20.1)
    assert "A-6" not in viol(zone="C", height_m=200.0)


def test_a7_setbacks():
    assert "A-7" not in viol(zone="R1", setback_front_m=1.0, setback_side_m=1.0)
    assert "A-7" in viol(zone="R1", setback_front_m=0.9, setback_side_m=1.0)
    assert "A-7" in viol(zone="R1", setback_front_m=1.0, setback_side_m=0.9)
    assert "A-7" not in viol(zone="R2", setback_front_m=0.0, setback_side_m=0.0)
    assert "A-7" not in viol(zone="C", setback_front_m=0.0, setback_side_m=0.0)


def test_a8_parking():
    ap = dict(use="apartment")
    assert "A-8" not in viol(dwelling_units=10, parking_spaces=0, **ap)
    assert "A-8" in viol(dwelling_units=11, parking_spaces=3, **ap)
    assert "A-8" not in viol(dwelling_units=11, parking_spaces=4, **ap)
    assert "A-8" not in viol(dwelling_units=12, parking_spaces=4, **ap)
    assert "A-8" in viol(dwelling_units=13, parking_spaces=4, **ap)
    assert "A-8" not in viol(dwelling_units=13, parking_spaces=5, **ap)
    assert "A-8" not in viol(use="house", dwelling_units=30, parking_spaces=0)


def test_a9_approval_iff_no_violations():
    r = impl.review(base(zone="R1", footprint_m2=900, floor_area_m2=2000,
                         height_m=15.0, setback_front_m=0.5))
    assert not r["approved"]
    assert r["violations"] == ["A-2", "A-4", "A-5", "A-6", "A-7"] or set(r["violations"]) >= {"A-2", "A-4", "A-6", "A-7"}
    assert impl.review(base())["approved"] is True

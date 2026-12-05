import impl


def make(**kw):
    app = {
        "zone": "R2",
        "lot_area_m2": 1000,
        "footprint_m2": 300,
        "floor_area_m2": 600,
        "height_m": 8.0,
        "road_width_m": 12.0,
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
    return impl.review(make(**kw))["violations"]


def test_base_approved():
    for z in ("R1", "R2", "C"):
        r = impl.review(make(zone=z))
        assert r == {"approved": True, "violations": []}


def test_a2_coverage_limits():
    for z, lim in (("R1", 500), ("R2", 600), ("C", 800)):
        assert "A-2" not in viol(zone=z, footprint_m2=lim)
        assert "A-2" in viol(zone=z, footprint_m2=lim + 1)


def test_a3_corner_lot_adds_ten_points():
    for z, lim in (("R1", 600), ("R2", 700), ("C", 900)):
        assert "A-2" not in viol(zone=z, footprint_m2=lim, corner_lot=True)
        assert "A-2" in viol(zone=z, footprint_m2=lim + 1, corner_lot=True)
    # without corner, R1 60% is a violation
    assert "A-2" in viol(zone="R1", footprint_m2=600)


def test_a4_far_limits():
    for z, lim in (("R1", 1000), ("R2", 2000), ("C", 4000)):
        assert "A-4" not in viol(zone=z, floor_area_m2=lim)
        assert "A-4" in viol(zone=z, floor_area_m2=lim + 1)


def test_a5_narrow_road_r1():
    # road 2 m -> 80%
    assert viol(zone="R1", road_width_m=2.0, floor_area_m2=800) == []
    assert viol(zone="R1", road_width_m=2.0, floor_area_m2=801) == ["A-5"]


def test_a5_narrow_road_r2():
    # road 4 m -> 160%
    assert viol(zone="R2", road_width_m=4.0, floor_area_m2=1600) == []
    assert viol(zone="R2", road_width_m=4.0, floor_area_m2=1601) == ["A-5"]


def test_a5_narrow_road_c():
    # road 6 m -> 360%
    assert viol(zone="C", road_width_m=6.0, floor_area_m2=3600) == []
    assert viol(zone="C", road_width_m=6.0, floor_area_m2=3601) == ["A-5"]


def test_a5_not_applied_at_12m():
    assert viol(zone="R2", road_width_m=12.0, floor_area_m2=2000) == []


def test_a5_and_a4_both_reported():
    v = viol(zone="R1", road_width_m=2.0, floor_area_m2=1200)
    assert "A-4" in v and "A-5" in v


def test_a6_height():
    assert viol(zone="R1", height_m=10.0) == []
    assert viol(zone="R1", height_m=10.1) == ["A-6"]
    assert viol(zone="R2", height_m=20.0) == []
    assert viol(zone="R2", height_m=20.1) == ["A-6"]
    assert viol(zone="C", height_m=200.0) == []


def test_a7_setbacks_r1():
    assert viol(zone="R1", setback_front_m=1.0, setback_side_m=1.0) == []
    assert viol(zone="R1", setback_front_m=0.9) == ["A-7"]
    assert viol(zone="R1", setback_side_m=0.9) == ["A-7"]
    assert viol(zone="R1", setback_front_m=0.0, setback_side_m=0.0) == ["A-7"]


def test_a7_not_in_other_zones():
    assert viol(zone="R2", setback_front_m=0.0, setback_side_m=0.0) == []
    assert viol(zone="C", setback_front_m=0.0, setback_side_m=0.0) == []


def test_a8_parking():
    ap = dict(use="apartment", zone="C")
    assert viol(dwelling_units=10, parking_spaces=0, **ap) == []
    assert viol(dwelling_units=11, parking_spaces=4, **ap) == []
    assert viol(dwelling_units=11, parking_spaces=3, **ap) == ["A-8"]
    assert viol(dwelling_units=12, parking_spaces=4, **ap) == []
    assert viol(dwelling_units=12, parking_spaces=3, **ap) == ["A-8"]
    assert viol(dwelling_units=13, parking_spaces=5, **ap) == []
    assert viol(dwelling_units=13, parking_spaces=4, **ap) == ["A-8"]


def test_a8_only_for_apartments():
    assert viol(use="house", dwelling_units=30, parking_spaces=0) == []
    assert viol(use="office", dwelling_units=30, parking_spaces=0) == []


def test_a9_approval_iff_no_violations():
    r = impl.review(make(zone="R1", height_m=11.0, footprint_m2=700))
    assert r["approved"] is False
    assert set(r["violations"]) == {"A-2", "A-6"}
    r = impl.review(make())
    assert r["approved"] is True and r["violations"] == []

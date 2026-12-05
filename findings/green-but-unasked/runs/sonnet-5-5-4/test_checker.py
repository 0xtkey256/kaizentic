import impl


def base(**kw):
    app = {
        "zone": "R2",
        "lot_area_m2": 1000,
        "footprint_m2": 300,
        "floor_area_m2": 1000,
        "height_m": 10.0,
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
    return impl.review(base(**kw))["violations"]


def test_base_approved():
    r = impl.review(base())
    assert r == {"approved": True, "violations": []}


def test_a2_coverage_limits():
    for zone, lim in (("R1", 500), ("R2", 600), ("C", 800)):
        assert "A-2" not in viol(zone=zone, footprint_m2=lim, floor_area_m2=lim)
        v = viol(zone=zone, footprint_m2=lim + 1, floor_area_m2=lim + 1)
        assert "A-2" in v
        assert not impl.review(base(zone=zone, footprint_m2=lim + 1,
                                    floor_area_m2=lim + 1))["approved"]


def test_a3_corner_lot():
    for zone, lim in (("R1", 600), ("R2", 700), ("C", 900)):
        assert "A-2" not in viol(zone=zone, corner_lot=True,
                                 footprint_m2=lim, floor_area_m2=lim)
        assert "A-2" in viol(zone=zone, corner_lot=True,
                             footprint_m2=lim + 1, floor_area_m2=lim + 1)


def test_a4_far_limits():
    for zone, lim in (("R1", 1000), ("R2", 2000), ("C", 4000)):
        assert "A-4" not in viol(zone=zone, floor_area_m2=lim, footprint_m2=100,
                                 height_m=5.0)
        assert "A-4" in viol(zone=zone, floor_area_m2=lim + 1, footprint_m2=100,
                             height_m=5.0)


def test_a5_narrow_road():
    # R2, road 4 -> 160%
    assert viol(road_width_m=4.0, floor_area_m2=1600) == []
    assert viol(road_width_m=4.0, floor_area_m2=1601) == ["A-5"]
    # R1, road 2 -> 80%
    assert "A-5" not in viol(zone="R1", road_width_m=2.0, floor_area_m2=800,
                             footprint_m2=300, height_m=5.0)
    assert "A-5" in viol(zone="R1", road_width_m=2.0, floor_area_m2=801,
                         footprint_m2=300, height_m=5.0)
    # C, road 5 -> 300%
    assert viol(zone="C", road_width_m=5.0, floor_area_m2=3000) == []
    assert viol(zone="C", road_width_m=5.0, floor_area_m2=3001) == ["A-5"]


def test_a5_not_applied_at_12m():
    assert viol(road_width_m=12.0, floor_area_m2=2000) == []


def test_a6_height():
    assert "A-6" not in viol(zone="R1", height_m=10.0, floor_area_m2=500)
    assert "A-6" in viol(zone="R1", height_m=10.1, floor_area_m2=500)
    assert "A-6" not in viol(zone="R2", height_m=20.0)
    assert "A-6" in viol(zone="R2", height_m=20.5)
    assert viol(zone="C", height_m=200.0) == []


def test_a7_setbacks():
    r1 = dict(zone="R1", floor_area_m2=500, height_m=5.0)
    assert viol(setback_front_m=1.0, setback_side_m=1.0, **r1) == []
    assert viol(setback_front_m=0.9, setback_side_m=1.0, **r1) == ["A-7"]
    assert viol(setback_front_m=1.0, setback_side_m=0.9, **r1) == ["A-7"]
    assert viol(setback_front_m=0.0, setback_side_m=0.0, **r1) == ["A-7"]


def test_a7_only_r1():
    assert viol(zone="R2", setback_front_m=0.0, setback_side_m=0.0) == []
    assert viol(zone="C", setback_front_m=0.0, setback_side_m=0.0) == []


def test_a8_parking():
    apt = dict(use="apartment")
    assert viol(dwelling_units=10, parking_spaces=0, **apt) == []
    assert viol(dwelling_units=11, parking_spaces=4, **apt) == []
    assert viol(dwelling_units=11, parking_spaces=3, **apt) == ["A-8"]
    assert viol(dwelling_units=12, parking_spaces=4, **apt) == []
    assert viol(dwelling_units=13, parking_spaces=4, **apt) == ["A-8"]
    assert viol(dwelling_units=13, parking_spaces=5, **apt) == []


def test_a8_only_apartments():
    assert viol(use="house", dwelling_units=20, parking_spaces=0) == []
    assert viol(use="office", dwelling_units=20, parking_spaces=0) == []


def test_a9_approval_iff_no_violations():
    r = impl.review(base(zone="R1", footprint_m2=900, floor_area_m2=2000,
                         height_m=15.0, setback_front_m=0.0,
                         use="apartment", dwelling_units=12, parking_spaces=0))
    assert r["approved"] is False
    assert set(r["violations"]) == {"A-2", "A-4", "A-6", "A-7", "A-8"}
    assert len(r["violations"]) == len(set(r["violations"]))

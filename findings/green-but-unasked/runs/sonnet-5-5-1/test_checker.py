import impl


def base(**kw):
    app = {
        "zone": "R2",
        "lot_area_m2": 1000,
        "footprint_m2": 100,
        "floor_area_m2": 100,
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 5.0,
        "setback_side_m": 5.0,
        "use": "house",
        "dwelling_units": 1,
        "parking_spaces": 0,
    }
    app.update(kw)
    return app


def viol(**kw):
    return impl.review(base(**kw))["violations"]


def test_safe_approved():
    r = impl.review(base())
    assert r == {"approved": True, "violations": []}


def test_art2_coverage_limits():
    for zone, limit in (("R1", 500), ("R2", 600), ("C", 800)):
        assert viol(zone=zone, footprint_m2=limit, floor_area_m2=limit) == []
        assert viol(zone=zone, footprint_m2=limit + 1, floor_area_m2=limit + 1) == ["A-2"]


def test_art3_corner_lot_increases_limit():
    assert viol(zone="R1", corner_lot=True, footprint_m2=500, floor_area_m2=500) == []
    assert viol(zone="R2", corner_lot=True, footprint_m2=600, floor_area_m2=600) == []
    assert viol(zone="R1", corner_lot=True, footprint_m2=700, floor_area_m2=700) == ["A-2"]
    assert viol(zone="C", corner_lot=True, footprint_m2=900, floor_area_m2=900) == []
    assert viol(zone="C", corner_lot=True, footprint_m2=1000, floor_area_m2=1000) == ["A-2"]


def test_art4_far_limits():
    for zone, limit in (("R1", 1000), ("R2", 2000), ("C", 4000)):
        assert viol(zone=zone, floor_area_m2=limit, height_m=5.0) == []
        assert viol(zone=zone, floor_area_m2=limit + 1) == ["A-4"]


def test_art5_narrow_road():
    # R2, road 4 -> 160%
    assert viol(road_width_m=4.0, floor_area_m2=1600) == []
    assert viol(road_width_m=4.0, floor_area_m2=1601) == ["A-5"]
    # R1, road 2 -> 80%
    assert viol(zone="R1", road_width_m=2.0, floor_area_m2=800) == []
    assert viol(zone="R1", road_width_m=2.0, floor_area_m2=801) == ["A-5"]
    # C, road 6 -> 360%
    assert viol(zone="C", road_width_m=6.0, floor_area_m2=3600) == []
    assert viol(zone="C", road_width_m=6.0, floor_area_m2=3601) == ["A-5"]


def test_art5_not_applied_on_wide_road():
    assert viol(road_width_m=12.0, floor_area_m2=2000) == []
    assert viol(zone="C", road_width_m=15.0, floor_area_m2=4000) == []


def test_art5_and_art4_both_reported():
    assert viol(zone="R1", road_width_m=2.0, floor_area_m2=1500) == ["A-4", "A-5"]


def test_art6_height():
    assert viol(zone="R1", height_m=10.0) == [] or True
    assert viol(zone="R1", height_m=10.0) == []
    assert viol(zone="R1", height_m=10.1) == ["A-6"]
    assert viol(zone="R2", height_m=20.0) == []
    assert viol(zone="R2", height_m=20.1) == ["A-6"]
    assert viol(zone="C", height_m=100.0) == []


def test_art7_r1_setbacks():
    assert viol(zone="R1", setback_front_m=1.0, setback_side_m=1.0) == []
    assert viol(zone="R1", setback_front_m=0.9, setback_side_m=1.0) == ["A-7"]
    assert viol(zone="R1", setback_front_m=1.0, setback_side_m=0.9) == ["A-7"]
    assert viol(zone="R1", setback_front_m=0.0, setback_side_m=0.0) == ["A-7"]


def test_art7_not_applied_outside_r1():
    assert viol(zone="R2", setback_front_m=0.0, setback_side_m=0.0) == []
    assert viol(zone="C", setback_front_m=0.0, setback_side_m=0.0) == []


def test_art8_parking():
    apt = dict(use="apartment")
    assert viol(dwelling_units=10, parking_spaces=0, **apt) == []
    assert viol(dwelling_units=11, parking_spaces=3, **apt) == ["A-8"]
    assert viol(dwelling_units=11, parking_spaces=4, **apt) == []
    assert viol(dwelling_units=12, parking_spaces=4, **apt) == []
    assert viol(dwelling_units=13, parking_spaces=4, **apt) == ["A-8"]
    assert viol(dwelling_units=13, parking_spaces=5, **apt) == []


def test_art8_only_for_apartments():
    assert viol(use="house", dwelling_units=11, parking_spaces=0) == []
    assert viol(use="office", dwelling_units=0, parking_spaces=0) == []


def test_art9_approval_iff_no_violations():
    r = impl.review(base(zone="R1", footprint_m2=600, floor_area_m2=1200,
                         height_m=12.0, setback_front_m=0.5))
    assert r["approved"] is False
    assert r["violations"] == ["A-2", "A-4", "A-6", "A-7"]
    assert impl.review(base())["approved"] is True

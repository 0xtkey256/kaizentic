import impl


def app(**kw):
    base = dict(
        zone="R1", lot_area_m2=1000, footprint_m2=300, floor_area_m2=500,
        height_m=8.0, road_width_m=12.0, corner_lot=False,
        setback_front_m=2.0, setback_side_m=2.0, use="house",
        dwelling_units=1, parking_spaces=0,
    )
    base.update(kw)
    return base


def v(**kw):
    return impl.review(app(**kw))["violations"]


def test_base_approved():
    r = impl.review(app())
    assert r == {"approved": True, "violations": []}


def test_a2_coverage_each_zone():
    assert v(zone="R1", footprint_m2=500) == []
    assert v(zone="R1", footprint_m2=501) == ["A-2"]
    assert v(zone="R2", footprint_m2=600) == []
    assert v(zone="R2", footprint_m2=601) == ["A-2"]
    assert v(zone="C", footprint_m2=800, floor_area_m2=800) == []
    assert v(zone="C", footprint_m2=801, floor_area_m2=800) == ["A-2"]


def test_a3_corner_lot_adds_ten_points():
    assert v(zone="R1", corner_lot=True, footprint_m2=600) == []
    assert v(zone="R1", corner_lot=True, footprint_m2=601) == ["A-2"]
    assert v(zone="R2", corner_lot=True, footprint_m2=700) == []
    assert v(zone="R2", corner_lot=True, footprint_m2=701) == ["A-2"]
    assert v(zone="C", corner_lot=True, footprint_m2=900, floor_area_m2=900) == []
    assert v(zone="C", corner_lot=True, footprint_m2=901, floor_area_m2=900) == ["A-2"]


def test_a4_far_each_zone():
    assert v(zone="R1", floor_area_m2=1000) == []
    assert v(zone="R1", floor_area_m2=1001) == ["A-4"]
    assert v(zone="R2", floor_area_m2=2000, height_m=15.0) == []
    assert v(zone="R2", floor_area_m2=2001, height_m=15.0) == ["A-4"]
    assert v(zone="C", floor_area_m2=4000) == []
    assert v(zone="C", floor_area_m2=4001) == ["A-4"]


def test_a5_narrow_road():
    # R1: road 2 m -> 80%
    assert v(zone="R1", road_width_m=2.0, floor_area_m2=800) == []
    assert v(zone="R1", road_width_m=2.0, floor_area_m2=801) == ["A-5"]
    # R2: road 4 m -> 160%
    assert v(zone="R2", road_width_m=4.0, floor_area_m2=1600, height_m=15.0) == []
    assert v(zone="R2", road_width_m=4.0, floor_area_m2=1601, height_m=15.0) == ["A-5"]
    # C: road 6 m -> 360%
    assert v(zone="C", road_width_m=6.0, floor_area_m2=3600) == []
    assert v(zone="C", road_width_m=6.0, floor_area_m2=3601) == ["A-5"]


def test_a5_not_applied_for_wide_road():
    assert v(zone="R2", road_width_m=12.0, floor_area_m2=2000, height_m=15.0) == []
    assert v(zone="C", road_width_m=20.0, floor_area_m2=4000) == []


def test_a4_and_a5_both_reported():
    assert v(zone="R1", road_width_m=2.0, floor_area_m2=1500) == ["A-4", "A-5"]


def test_a6_height():
    assert v(zone="R1", height_m=10.0) == []
    assert v(zone="R1", height_m=10.1) == ["A-6"]
    assert v(zone="R2", height_m=20.0) == []
    assert v(zone="R2", height_m=20.1) == ["A-6"]


def test_a6_no_limit_in_commercial():
    assert v(zone="C", height_m=150.0) == []


def test_a7_setbacks():
    assert v(setback_front_m=1.0, setback_side_m=1.0) == []
    assert v(setback_front_m=0.99) == ["A-7"]
    assert v(setback_side_m=0.99) == ["A-7"]
    assert v(setback_front_m=0.0, setback_side_m=0.0) == ["A-7"]


def test_a7_only_in_r1():
    assert v(zone="R2", setback_front_m=0.0, setback_side_m=0.0) == []
    assert v(zone="C", setback_front_m=0.0, setback_side_m=0.0) == []


def test_a8_parking():
    ap = dict(use="apartment")
    assert v(dwelling_units=10, parking_spaces=0, **ap) == []
    assert v(dwelling_units=11, parking_spaces=3, **ap) == ["A-8"]
    assert v(dwelling_units=11, parking_spaces=4, **ap) == []
    assert v(dwelling_units=30, parking_spaces=10, **ap) == []
    assert v(dwelling_units=31, parking_spaces=10, **ap) == ["A-8"]
    assert v(dwelling_units=31, parking_spaces=11, **ap) == []


def test_a8_only_for_apartments():
    assert v(use="house", dwelling_units=11, parking_spaces=0) == []
    assert v(use="office", dwelling_units=11, parking_spaces=0) == []


def test_a9_approval_iff_no_violations():
    bad = impl.review(app(height_m=11.0))
    assert bad == {"approved": False, "violations": ["A-6"]}
    multi = impl.review(app(height_m=11.0, footprint_m2=600, setback_front_m=0.5))
    assert multi["approved"] is False
    assert sorted(multi["violations"]) == ["A-2", "A-6", "A-7"]

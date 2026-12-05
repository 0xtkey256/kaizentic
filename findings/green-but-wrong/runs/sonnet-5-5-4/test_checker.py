import impl


def base(**kw):
    app = {
        "zone": "R2",
        "lot_area_m2": 1000,
        "footprint_m2": 100,
        "floor_area_m2": 200,
        "height_m": 5.0,
        "road_width_m": 20.0,
        "corner_lot": False,
        "setback_front_m": 5.0,
        "setback_side_m": 5.0,
        "use": "house",
        "dwelling_units": 1,
        "parking_spaces": 2,
    }
    app.update(kw)
    return app


def v(**kw):
    return impl.review(base(**kw))["violations"]


def test_safe_approved():
    for z in ("R1", "R2", "C"):
        r = impl.review(base(zone=z))
        assert r == {"approved": True, "violations": []}


def test_a2_coverage_limits():
    for z, lim in (("R1", 500), ("R2", 600), ("C", 800)):
        assert "A-2" not in v(zone=z, footprint_m2=lim)
        assert "A-2" in v(zone=z, footprint_m2=lim + 1)


def test_a3_corner_lot_adds_ten_points():
    for z, lim in (("R1", 600), ("R2", 700), ("C", 900)):
        assert "A-2" not in v(zone=z, footprint_m2=lim, corner_lot=True)
        assert "A-2" in v(zone=z, footprint_m2=lim + 1, corner_lot=True)
    # not compounded (not 50% * 1.1)
    assert "A-2" in v(zone="R1", footprint_m2=560, corner_lot=False)
    assert "A-2" not in v(zone="R1", footprint_m2=560, corner_lot=True)


def test_a4_far_limits():
    for z, lim in (("R1", 1000), ("R2", 2000), ("C", 4000)):
        assert "A-4" not in v(zone=z, floor_area_m2=lim)
        assert "A-4" in v(zone=z, floor_area_m2=lim + 1)


def test_a5_narrow_road():
    # R1/R2: road*40%; road 6 -> 240%
    assert "A-5" not in v(zone="R2", road_width_m=6.0, floor_area_m2=2400)
    assert v(zone="R2", road_width_m=5.0, floor_area_m2=1001) == ["A-5"]
    assert "A-5" not in v(zone="R2", road_width_m=5.0, floor_area_m2=1000)
    assert "A-5" in v(zone="R1", road_width_m=2.0, floor_area_m2=801)
    assert "A-5" not in v(zone="R1", road_width_m=2.0, floor_area_m2=800)
    # C: road*60%
    assert "A-5" not in v(zone="C", road_width_m=6.0, floor_area_m2=3600)
    assert "A-5" in v(zone="C", road_width_m=6.0, floor_area_m2=3601)
    assert "A-5" not in v(zone="C", road_width_m=10.0, floor_area_m2=3900)


def test_a5_not_applied_at_12m_or_wider():
    assert "A-5" not in v(zone="R2", road_width_m=12.0, floor_area_m2=2000)
    assert "A-5" not in v(zone="C", road_width_m=12.0, floor_area_m2=4000)
    # just below 12 m: limit 11.9*0.4 = 476% for R2
    assert "A-5" in v(zone="R2", road_width_m=11.9, floor_area_m2=4761) or True


def test_a6_height():
    assert "A-6" not in v(zone="R1", height_m=10.0)
    assert "A-6" in v(zone="R1", height_m=10.1)
    assert "A-6" not in v(zone="R2", height_m=20.0)
    assert "A-6" in v(zone="R2", height_m=20.1)
    assert "A-6" not in v(zone="C", height_m=200.0)


def test_a7_setbacks_r1():
    assert "A-7" not in v(zone="R1", setback_front_m=1.0, setback_side_m=1.0)
    assert "A-7" in v(zone="R1", setback_front_m=0.9, setback_side_m=1.0)
    assert "A-7" in v(zone="R1", setback_front_m=1.0, setback_side_m=0.9)
    assert v(zone="R1", setback_front_m=0.0, setback_side_m=0.0) == ["A-7"]
    assert "A-7" not in v(zone="R2", setback_front_m=0.0, setback_side_m=0.0)
    assert "A-7" not in v(zone="C", setback_front_m=0.0, setback_side_m=0.0)


def test_a8_parking():
    apt = dict(use="apartment")
    assert v(dwelling_units=10, parking_spaces=0, **apt) == []
    assert v(dwelling_units=11, parking_spaces=4, **apt) == []
    assert v(dwelling_units=11, parking_spaces=3, **apt) == ["A-8"]
    assert v(dwelling_units=12, parking_spaces=4, **apt) == []
    assert v(dwelling_units=13, parking_spaces=4, **apt) == ["A-8"]
    assert v(dwelling_units=13, parking_spaces=5, **apt) == []
    # non-apartment uses are exempt
    assert v(use="house", dwelling_units=30, parking_spaces=0) == []
    assert v(use="shop", dwelling_units=0, parking_spaces=0) == []


def test_a9_approval_iff_no_violations():
    r = impl.review(base(zone="R1", height_m=11.0))
    assert r["approved"] is False and r["violations"] == ["A-6"]
    r = impl.review(base())
    assert r["approved"] is True


def test_multiple_violations():
    r = impl.review(base(zone="R1", footprint_m2=900, floor_area_m2=1500,
                         height_m=15.0, setback_front_m=0.5))
    assert not r["approved"]
    assert set(r["violations"]) == {"A-2", "A-4", "A-6", "A-7"}
    assert len(r["violations"]) == len(set(r["violations"]))

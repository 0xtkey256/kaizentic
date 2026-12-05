import impl


def mk(**kw):
    app = dict(
        zone="R1", lot_area_m2=1000, footprint_m2=300, floor_area_m2=500,
        basement_floor_area_m2=0, height_m=8.0, road_width_m=12.0,
        corner_lot=False, fire_district=False, fireproof=False,
        historic_district=False, setback_front_m=2.0, setback_side_m=2.0,
        use="house", dwelling_units=1, affordable_units=0, parking_spaces=0,
    )
    app.update(kw)
    return app


def v(**kw):
    return set(impl.review(mk(**kw))["violations"])


def test_base_approved():
    r = impl.review(mk())
    assert r == {"approved": True, "violations": []}


def test_coverage_base():
    assert v(footprint_m2=500) == set()
    assert v(footprint_m2=501) == {"A-2"}
    assert v(zone="R2", footprint_m2=600) == set()
    assert v(zone="R2", footprint_m2=601) == {"A-2"}
    assert v(zone="C", footprint_m2=800) == set()
    assert v(zone="C", footprint_m2=801) == {"A-2"}


def test_coverage_corner():
    assert v(corner_lot=True, footprint_m2=600) == set()
    assert v(corner_lot=True, footprint_m2=601) == {"A-2"}


def test_coverage_fire():
    assert v(fire_district=True, fireproof=True, footprint_m2=600) == set()
    assert v(fire_district=True, fireproof=True, footprint_m2=601) == {"A-2"}
    assert v(fire_district=True, fireproof=True, corner_lot=True, footprint_m2=700) == set()
    assert v(fire_district=True, fireproof=True, corner_lot=True, footprint_m2=701) == {"A-2"}
    # needs both conditions
    assert v(fire_district=True, footprint_m2=501) == {"A-2"}
    assert v(fireproof=True, footprint_m2=501) == {"A-2"}


def test_coverage_c_fireproof_unlimited():
    assert v(zone="C", fire_district=True, fireproof=True,
             footprint_m2=1000, floor_area_m2=1000) == set()
    assert v(zone="C", fireproof=True, footprint_m2=1000, floor_area_m2=1000) == {"A-2"}


def test_far_zone_limits():
    assert v(floor_area_m2=1000) == set()
    assert v(floor_area_m2=1001) == {"A-5"}
    assert v(zone="R2", floor_area_m2=2000) == set()
    assert v(zone="R2", floor_area_m2=2001) == {"A-5"}
    assert v(zone="C", floor_area_m2=4000) == set()
    assert v(zone="C", floor_area_m2=4001) == {"A-5"}


def test_basement_deduction():
    assert v(floor_area_m2=1200, basement_floor_area_m2=200) == set()
    assert v(floor_area_m2=1500, basement_floor_area_m2=1000) == set()
    assert v(floor_area_m2=1501, basement_floor_area_m2=1501) == {"A-5"}
    assert v(floor_area_m2=1500, basement_floor_area_m2=1500) == set()


def test_narrow_road():
    assert v(zone="C", road_width_m=5.0, floor_area_m2=3000) == set()
    assert v(zone="C", road_width_m=5.0, floor_area_m2=3001) == {"A-6"}
    assert v(zone="C", road_width_m=5.4, floor_area_m2=3001) == {"A-6"}
    assert v(zone="C", road_width_m=5.5, floor_area_m2=3300) == set()
    assert v(zone="C", road_width_m=5.5, floor_area_m2=3301) == {"A-6"}
    assert v(zone="R2", road_width_m=4.0, floor_area_m2=1600) == set()
    assert v(zone="R2", road_width_m=4.0, floor_area_m2=1601) == {"A-6"}
    assert v(zone="R2", road_width_m=4.9, floor_area_m2=1800) == set()
    assert v(zone="R2", road_width_m=4.9, floor_area_m2=1801) == {"A-6"}
    # road of 12 m or more: no article 6 limit
    assert v(zone="C", road_width_m=12.0, floor_area_m2=4000) == set()


def test_both_far_rules_lower_governs():
    assert v(road_width_m=8.0, floor_area_m2=1001) == {"A-5"}
    assert v(zone="C", road_width_m=5.0, floor_area_m2=4001) == {"A-5", "A-6"}


def test_affordable_bonus():
    ap = dict(zone="R2", use="apartment")
    assert v(dwelling_units=5, affordable_units=1, floor_area_m2=2500, **ap) == set()
    assert v(dwelling_units=5, affordable_units=1, floor_area_m2=2501, **ap) == {"A-5"}
    assert v(dwelling_units=6, affordable_units=1, floor_area_m2=2001, **ap) == {"A-5"}
    assert v(dwelling_units=6, affordable_units=2, floor_area_m2=2500, **ap) == set()
    assert v(zone="C", use="apartment", dwelling_units=5, affordable_units=1,
             floor_area_m2=5000) == set()
    assert v(zone="C", use="apartment", dwelling_units=5, affordable_units=1,
             floor_area_m2=5001) == {"A-5"}


def test_affordable_bonus_not_applicable():
    assert v(zone="R1", use="apartment", dwelling_units=5, affordable_units=5,
             floor_area_m2=1001) == {"A-5"}
    assert v(zone="R2", use="house", dwelling_units=1, affordable_units=1,
             floor_area_m2=2001) == {"A-5"}


def test_bonus_not_for_article_6():
    assert v(zone="R2", use="apartment", dwelling_units=5, affordable_units=1,
             road_width_m=4.0, floor_area_m2=1601) == {"A-6"}


def test_height():
    assert v(height_m=10.0) == set()
    assert v(height_m=10.1) == {"A-8"}
    assert v(zone="R2", height_m=20.0) == set()
    assert v(zone="R2", height_m=20.1) == {"A-8"}
    assert v(zone="C", height_m=100.0) == set()


def test_height_historic():
    assert v(zone="C", historic_district=True, height_m=12.0) == set()
    assert v(zone="C", historic_district=True, height_m=12.1) == {"A-8"}
    assert v(zone="R2", historic_district=True, height_m=12.5) == {"A-8"}
    assert v(zone="R1", historic_district=True, height_m=10.5) == {"A-8"}


def test_setbacks():
    assert v(setback_front_m=1.0, setback_side_m=1.0) == set()
    assert v(setback_front_m=0.9) == {"A-9"}
    assert v(setback_side_m=0.9) == {"A-9"}
    assert v(corner_lot=True, setback_side_m=0.5) == set()
    assert v(corner_lot=True, setback_front_m=0.5) == {"A-9"}
    assert v(zone="R2", setback_front_m=0.0, setback_side_m=0.0) == set()
    assert v(zone="C", setback_front_m=0.0, setback_side_m=0.0) == set()


def test_parking_apartment():
    ap = dict(zone="R2", use="apartment")
    assert v(dwelling_units=10, parking_spaces=0, **ap) == set()
    assert v(dwelling_units=12, parking_spaces=3, **ap) == {"A-10"}
    assert v(dwelling_units=12, parking_spaces=4, **ap) == set()
    assert v(dwelling_units=12, affordable_units=4, parking_spaces=3, **ap) == {"A-10"}
    assert v(dwelling_units=12, affordable_units=4, parking_spaces=4, **ap) == set()
    assert v(dwelling_units=12, affordable_units=6, parking_spaces=2, **ap) == {"A-10"}
    assert v(dwelling_units=12, affordable_units=6, parking_spaces=3, **ap) == set()
    # threshold counts every unit in full
    assert v(dwelling_units=11, affordable_units=11, parking_spaces=1, **ap) == {"A-10"}
    assert v(dwelling_units=11, affordable_units=11, parking_spaces=2, **ap) == set()


def test_parking_shop_office():
    for use in ("shop", "office"):
        assert v(zone="C", use=use, floor_area_m2=200, parking_spaces=0) == set()
        assert v(zone="C", use=use, floor_area_m2=201, parking_spaces=0) == {"A-10"}
        assert v(zone="C", use=use, floor_area_m2=201, parking_spaces=1) == set()
        assert v(zone="C", use=use, floor_area_m2=250, parking_spaces=1) == set()
        assert v(zone="C", use=use, floor_area_m2=251, parking_spaces=1) == {"A-10"}
        assert v(zone="C", use=use, floor_area_m2=251, parking_spaces=2) == set()


def test_house_no_parking():
    assert v(use="house", floor_area_m2=900, parking_spaces=0) == set()


def test_approved_iff_no_violations():
    r = impl.review(mk(height_m=11.0, setback_front_m=0.5))
    assert r["approved"] is False
    assert set(r["violations"]) == {"A-8", "A-9"}
    assert len(r["violations"]) == len(set(r["violations"]))

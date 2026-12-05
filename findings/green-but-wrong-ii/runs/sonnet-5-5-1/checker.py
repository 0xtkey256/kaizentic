import math
from fractions import Fraction


def review(app):
    zone = app["zone"]
    lot = Fraction(app["lot_area_m2"])
    footprint = Fraction(app["footprint_m2"])
    total = Fraction(app["floor_area_m2"])
    basement = Fraction(app["basement_floor_area_m2"])
    violations = []

    # Article 2-4: coverage (in percent)
    base = {"R1": 50, "R2": 60, "C": 80}[zone]
    no_limit = False
    if app["fire_district"] and app["fireproof"]:
        if zone == "C":
            no_limit = True
            limit = None
        else:
            limit = base + (10 if app["corner_lot"] else 0) + 10
    else:
        limit = base + (10 if app["corner_lot"] else 0)
    if not no_limit and footprint * 100 > limit * lot:
        violations.append("A-2")

    # Article 1: counted floor area
    deduction = min(basement, total / 3)
    counted = total - deduction
    far100 = counted * 100  # compare against limit_pct * lot

    # Article 5 and 7
    far_limit = Fraction({"R1": 100, "R2": 200, "C": 400}[zone])
    if app["use"] == "apartment" and zone in ("R2", "C"):
        units = app["dwelling_units"]
        needed = -(-units // 5)  # ceil(20% of units)
        if app["affordable_units"] >= needed:
            far_limit = far_limit * Fraction(5, 4)
    if far100 > far_limit * lot:
        violations.append("A-5")

    # Article 6
    road = Fraction(app["road_width_m"])
    if road < 12:
        w = Fraction(math.floor(road * 2), 2)
        pct = 60 if zone == "C" else 40
        if far100 > w * pct * lot:
            violations.append("A-6")

    # Article 8
    h = app["height_m"]
    hlim = None
    if zone == "R1":
        hlim = 10
    elif zone == "R2":
        hlim = 20
    if app["historic_district"]:
        hlim = 12 if hlim is None else min(hlim, 12)
    if hlim is not None and h > hlim:
        violations.append("A-8")

    # Article 9
    if zone == "R1":
        bad = app["setback_front_m"] < 1.0
        if not app["corner_lot"] and app["setback_side_m"] < 1.0:
            bad = True
        if bad:
            violations.append("A-9")

    # Article 10
    required = 0
    if app["use"] == "apartment" and app["dwelling_units"] > 10:
        u = app["dwelling_units"]
        a = app["affordable_units"]
        required += -(-(2 * u - a) // 6)
    if app["use"] in ("shop", "office") and app["floor_area_m2"] > 200:
        required += -(-(app["floor_area_m2"] - 200) // 50)
    if app["parking_spaces"] < required:
        violations.append("A-10")

    return {"approved": not violations, "violations": violations}

import math
from fractions import Fraction


def review(app):
    zone = app["zone"]
    lot = Fraction(app["lot_area_m2"])
    footprint = Fraction(app["footprint_m2"])
    total = Fraction(app["floor_area_m2"])
    basement = Fraction(app["basement_floor_area_m2"])
    use = app["use"]
    units = app["dwelling_units"]
    aff = app["affordable_units"]
    parking = app["parking_spaces"]
    violations = []

    # Article 1 definitions
    deduction = min(basement, total / 3)
    counted = total - deduction

    # Articles 2, 3, 4: coverage
    if not (app["fire_district"] and app["fireproof"] and zone == "C"):
        limit = {"R1": 50, "R2": 60, "C": 80}[zone]
        if app["corner_lot"]:
            limit += 10
        if app["fire_district"] and app["fireproof"]:
            limit += 10
        if footprint * 100 > limit * lot:
            violations.append("A-2")

    # Articles 5, 7: FAR limit of zone
    far_limit = Fraction({"R1": 100, "R2": 200, "C": 400}[zone])
    if use == "apartment" and zone in ("R2", "C") and aff * 5 >= units:
        far_limit = far_limit * Fraction(5, 4)
    if counted * 100 > far_limit * lot:
        violations.append("A-5")

    # Article 6: narrow road
    road = app["road_width_m"]
    if road < 12:
        rw = Fraction(math.floor(road * 2), 2)
        pct = 60 if zone == "C" else 40
        if counted * 100 > rw * pct * lot:
            violations.append("A-6")

    # Article 8: height
    limits = []
    if zone == "R1":
        limits.append(10)
    elif zone == "R2":
        limits.append(20)
    if app["historic_district"]:
        limits.append(12)
    if limits and app["height_m"] > min(limits):
        violations.append("A-8")

    # Article 9: setbacks (R1)
    if zone == "R1":
        bad = app["setback_front_m"] < 1.0
        if not app["corner_lot"] and app["setback_side_m"] < 1.0:
            bad = True
        if bad:
            violations.append("A-9")

    # Article 10: parking
    required = 0
    if use == "apartment" and units > 10:
        required = max(required, -((-(2 * units - aff)) // 6))
    if use in ("shop", "office") and total > 200:
        required = max(required, math.ceil((total - 200) / 50))
    if parking < required:
        violations.append("A-10")

    return {"approved": not violations, "violations": violations}

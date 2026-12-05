from fractions import Fraction
import math


def _ceil_frac(x):
    return math.ceil(x)


def review(app):
    zone = app["zone"]
    lot = app["lot_area_m2"]
    footprint = app["footprint_m2"]
    total = app["floor_area_m2"]
    basement = app["basement_floor_area_m2"]
    violations = []

    # Article 2-4: coverage (percentage points, compared exactly)
    base = {"R1": 50, "R2": 60, "C": 80}[zone]
    unlimited = False
    limit = base
    if app["corner_lot"]:
        limit += 10
    if app["fire_district"] and app["fireproof"]:
        if zone == "C":
            unlimited = True
        else:
            limit = base + (10 if app["corner_lot"] else 0) + 10
    if not unlimited and footprint * 100 > limit * lot:
        violations.append("A-2")

    # Article 1: counted floor area
    deduction = min(Fraction(basement), Fraction(total, 3))
    counted = Fraction(total) - deduction
    far = counted / lot  # ratio

    # Article 5 / 7
    far_limit = Fraction({"R1": 100, "R2": 200, "C": 400}[zone], 100)
    units = app["dwelling_units"]
    aff = app["affordable_units"]
    if app["use"] == "apartment" and zone in ("R2", "C") and units > 0:
        needed = _ceil_frac(Fraction(units, 5))
        if aff >= needed:
            far_limit = far_limit * Fraction(5, 4)
    if far > far_limit:
        violations.append("A-5")

    # Article 6
    road = Fraction(app["road_width_m"])
    if road < 12:
        w = Fraction(math.floor(road * 2), 2)
        rate = Fraction(60, 100) if zone == "C" else Fraction(40, 100)
        if far > w * rate:
            violations.append("A-6")

    # Article 8
    h = Fraction(app["height_m"])
    hlim = None
    if zone == "R1":
        hlim = Fraction(10)
    elif zone == "R2":
        hlim = Fraction(20)
    if app["historic_district"]:
        hlim = Fraction(12) if hlim is None else min(hlim, Fraction(12))
    if hlim is not None and h > hlim:
        violations.append("A-8")

    # Article 9
    if zone == "R1":
        bad = Fraction(app["setback_front_m"]) < 1
        if not app["corner_lot"] and Fraction(app["setback_side_m"]) < 1:
            bad = True
        if bad:
            violations.append("A-9")

    # Article 10
    required = 0
    if app["use"] == "apartment" and units > 10:
        eff = Fraction(units) - Fraction(aff, 2)
        required = max(required, _ceil_frac(eff / 3))
    if app["use"] in ("shop", "office") and total > 200:
        required = max(required, _ceil_frac(Fraction(total - 200, 50)))
    if app["parking_spaces"] < required:
        violations.append("A-10")

    return {"approved": not violations, "violations": violations}

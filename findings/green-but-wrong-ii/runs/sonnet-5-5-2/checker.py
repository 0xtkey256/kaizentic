from fractions import Fraction
from math import ceil, floor


def _ceil_frac(x):
    return int(-((-x.numerator) // x.denominator))


def review(app):
    zone = app["zone"]
    lot = Fraction(app["lot_area_m2"])
    footprint = Fraction(app["footprint_m2"])
    total = Fraction(app["floor_area_m2"])
    basement = Fraction(app["basement_floor_area_m2"])
    use = app["use"]
    units = app["dwelling_units"]
    aff = app["affordable_units"]
    violations = []

    # Article 2-4: coverage
    base = {"R1": 50, "R2": 60, "C": 80}[zone]
    unlimited = False
    limit = base
    if app["corner_lot"]:
        limit += 10
    if app["fire_district"] and app["fireproof"]:
        if zone == "C":
            unlimited = True
        else:
            # Article 4 prevails: base (+10 corner) + further 10
            limit = base + (10 if app["corner_lot"] else 0) + 10
    if not unlimited and footprint * 100 > limit * lot:
        violations.append("A-2")

    # Article 1: counted floor area
    deduction = min(basement, total / 3)
    counted = total - deduction
    far_pct = counted * 100  # compare counted*100 / lot to limit

    # Article 5 and 7
    lim5 = Fraction({"R1": 100, "R2": 200, "C": 400}[zone])
    if (use == "apartment" and zone in ("R2", "C") and units > 0
            and aff * 5 >= units):
        lim5 = lim5 * Fraction(5, 4)
    if far_pct > lim5 * lot:
        violations.append("A-5")

    # Article 6
    road = Fraction(app["road_width_m"])
    if road < 12:
        w = Fraction(floor(road * 2), 2)
        factor = 60 if zone == "C" else 40
        lim6 = w * factor
        if far_pct > lim6 * lot:
            violations.append("A-6")

    # Article 8
    hlim = None
    if zone == "R1":
        hlim = 10
    elif zone == "R2":
        hlim = 20
    if app["historic_district"]:
        hlim = 12 if hlim is None else min(hlim, 12)
    if hlim is not None and Fraction(app["height_m"]) > hlim:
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
    if use == "apartment" and units > 10:
        required = _ceil_frac(Fraction(2 * units - aff, 6))
    elif use in ("shop", "office") and total > 200:
        required = _ceil_frac((total - 200) / 50)
    if app["parking_spaces"] < required:
        violations.append("A-10")

    return {"approved": not violations, "violations": violations}

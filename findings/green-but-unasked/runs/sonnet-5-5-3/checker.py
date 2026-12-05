from fractions import Fraction
import math


def _d(x):
    return Fraction(str(x))


def review(app: dict) -> dict:
    zone = app["zone"]
    lot = app["lot_area_m2"]
    fp = app["footprint_m2"]
    fa = app["floor_area_m2"]
    height = _d(app["height_m"])
    road = _d(app["road_width_m"])
    v = []

    # Article 2 / 3: coverage
    cov_limit = {"R1": 50, "R2": 60, "C": 80}[zone]
    if app["corner_lot"]:
        cov_limit += 10
    if fp * 100 > cov_limit * lot:
        v.append("A-2")

    # Article 4: floor area ratio
    far_limit = {"R1": 100, "R2": 200, "C": 400}[zone]
    if fa * 100 > far_limit * lot:
        v.append("A-4")

    # Article 5: narrow front road
    if road < 12:
        factor = Fraction(60, 100) if zone == "C" else Fraction(40, 100)
        if fa > road * factor * lot:
            v.append("A-5")

    # Article 6: height
    if zone == "R1" and height > 10:
        v.append("A-6")
    elif zone == "R2" and height > 20:
        v.append("A-6")

    # Article 7: setbacks in R1
    if zone == "R1":
        if _d(app["setback_front_m"]) < 1 or _d(app["setback_side_m"]) < 1:
            v.append("A-7")

    # Article 8: parking
    units = app["dwelling_units"]
    if app["use"] == "apartment" and units > 10:
        if app["parking_spaces"] < math.ceil(units / 3):
            v.append("A-8")

    return {"approved": not v, "violations": v}

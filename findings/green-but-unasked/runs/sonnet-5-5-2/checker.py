from fractions import Fraction
import math

COVERAGE = {"R1": 50, "R2": 60, "C": 80}
FAR = {"R1": 100, "R2": 200, "C": 400}
ROAD_FACTOR = {"R1": 40, "R2": 40, "C": 60}
HEIGHT = {"R1": 10, "R2": 20}


def _f(x):
    return Fraction(repr(x)) if isinstance(x, float) else Fraction(x)


def review(app: dict) -> dict:
    zone = app["zone"]
    lot = _f(app["lot_area_m2"])
    footprint = _f(app["footprint_m2"])
    floor = _f(app["floor_area_m2"])
    violations = []

    # Article 2 and 3
    limit = COVERAGE[zone] + (10 if app["corner_lot"] else 0)
    if footprint * 100 > limit * lot:
        violations.append("A-2")

    # Article 4
    if floor * 100 > FAR[zone] * lot:
        violations.append("A-4")

    # Article 5
    road = _f(app["road_width_m"])
    if road < 12:
        if floor * 100 > road * ROAD_FACTOR[zone] * lot:
            violations.append("A-5")

    # Article 6
    if zone in HEIGHT and _f(app["height_m"]) > HEIGHT[zone]:
        violations.append("A-6")

    # Article 7
    if zone == "R1":
        if _f(app["setback_front_m"]) < 1 or _f(app["setback_side_m"]) < 1:
            violations.append("A-7")

    # Article 8
    if app["use"] == "apartment" and app["dwelling_units"] > 10:
        needed = math.ceil(app["dwelling_units"] / 3)
        if app["parking_spaces"] < needed:
            violations.append("A-8")

    return {"approved": not violations, "violations": violations}

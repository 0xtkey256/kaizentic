from fractions import Fraction
from math import ceil

_COVERAGE = {"R1": 50, "R2": 60, "C": 80}
_FAR = {"R1": 100, "R2": 200, "C": 400}
_ROAD_FACTOR = {"R1": 40, "R2": 40, "C": 60}
_HEIGHT = {"R1": 10, "R2": 20}


def _frac(x):
    if isinstance(x, float):
        return Fraction(repr(x))
    return Fraction(x)


def review(app: dict) -> dict:
    zone = app["zone"]
    lot = _frac(app["lot_area_m2"])
    footprint = _frac(app["footprint_m2"])
    floor = _frac(app["floor_area_m2"])
    violations = []

    # Article 2 / 3: coverage (percent points)
    limit = _COVERAGE[zone]
    if app["corner_lot"]:
        limit += 10
    if footprint * 100 > lot * limit:
        violations.append("A-2")

    # Article 4: floor area ratio
    if floor * 100 > lot * _FAR[zone]:
        violations.append("A-4")

    # Article 5: narrow road
    road = _frac(app["road_width_m"])
    if road < 12:
        if floor * 100 > lot * road * _ROAD_FACTOR[zone]:
            violations.append("A-5")

    # Article 6: height
    if zone in _HEIGHT and _frac(app["height_m"]) > _HEIGHT[zone]:
        violations.append("A-6")

    # Article 7: setbacks in R1
    if zone == "R1":
        if _frac(app["setback_front_m"]) < 1 or _frac(app["setback_side_m"]) < 1:
            violations.append("A-7")

    # Article 8: parking
    units = app["dwelling_units"]
    if app["use"] == "apartment" and units > 10:
        if app["parking_spaces"] < ceil(units / 3):
            violations.append("A-8")

    return {"approved": not violations, "violations": violations}

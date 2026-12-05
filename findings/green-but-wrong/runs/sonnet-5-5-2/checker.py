from fractions import Fraction
from math import ceil

_COVERAGE = {"R1": 50, "R2": 60, "C": 80}
_FAR = {"R1": 100, "R2": 200, "C": 400}
_HEIGHT = {"R1": 10, "R2": 20}
_ROAD_FACTOR = {"R1": 40, "R2": 40, "C": 60}


def _fr(x):
    return Fraction(str(x)) if isinstance(x, float) else Fraction(x)


def review(app: dict) -> dict:
    zone = app["zone"]
    lot = _fr(app["lot_area_m2"])
    footprint = _fr(app["footprint_m2"])
    floor = _fr(app["floor_area_m2"])
    violations = []

    # Article 2 / 3: coverage (corner lot adds 10 percentage points)
    cov_limit = _COVERAGE[zone] + (10 if app["corner_lot"] else 0)
    if footprint * 100 > cov_limit * lot:
        violations.append("A-2")

    # Article 4: floor area ratio
    if floor * 100 > _FAR[zone] * lot:
        violations.append("A-4")

    # Article 5: narrow front road
    road = _fr(app["road_width_m"])
    if road < 12 and floor * 100 > road * _ROAD_FACTOR[zone] * lot:
        violations.append("A-5")

    # Article 6: height
    if zone in _HEIGHT and _fr(app["height_m"]) > _HEIGHT[zone]:
        violations.append("A-6")

    # Article 7: R1 setbacks
    if zone == "R1" and (_fr(app["setback_front_m"]) < 1
                         or _fr(app["setback_side_m"]) < 1):
        violations.append("A-7")

    # Article 8: apartment parking
    units = app["dwelling_units"]
    if app["use"] == "apartment" and units > 10:
        if app["parking_spaces"] < ceil(units / 3):
            violations.append("A-8")

    return {"approved": not violations, "violations": violations}

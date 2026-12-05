"""Building-permit checker for the fictional Model Zoning Ordinance (Kaizentic demo).

Standard library only. Calculations use exact rational arithmetic, so limits
such as 4.1 m x 40% = 164% compare exactly at their boundaries.

Interpretations:
- Art. 3, per the city's binding clarification: a corner lot adds 10 percentage
  points to the Article 2 limit (R1 50 -> 60). A building that breaks this
  increased limit is reported as "A-2", because Article 3 only changes the
  Article 2 limit and does not create a separate duty.
- Art. 5 is a separate limit from Art. 4. It applies only when the road is
  strictly narrower than 12 m, and it is reported as "A-5".
- Art. 6 sets no height limit for zone C.
- Art. 8 applies only when use == "apartment" and dwelling_units > 10.
- Art. 9: approved if and only if the list of violations is empty.
"""
from fractions import Fraction
import math

_COVERAGE_PCT = {"R1": 50, "R2": 60, "C": 80}
_CORNER_BONUS_PCT = 10
_FAR_PCT = {"R1": 100, "R2": 200, "C": 400}
_ROAD_FACTOR_PCT = {"R1": 40, "R2": 40, "C": 60}
_ROAD_THRESHOLD_M = 12
_HEIGHT_LIMIT_M = {"R1": 10, "R2": 20}
_MIN_SETBACK_R1_M = 1
_APARTMENT_UNIT_THRESHOLD = 10
_UNITS_PER_SPACE = 3


def _q(x):
    """Convert to an exact Fraction. Floats are converted through their decimal text."""
    if isinstance(x, Fraction):
        return x
    if isinstance(x, int):
        return Fraction(x)
    return Fraction(str(x))


def _check(app):
    zone = app["zone"]
    if zone not in _COVERAGE_PCT:
        raise ValueError(f"unknown zone: {zone!r}")

    lot = _q(app["lot_area_m2"])
    footprint = _q(app["footprint_m2"])
    floor_area = _q(app["floor_area_m2"])
    height = _q(app["height_m"])
    road = _q(app["road_width_m"])
    if lot <= 0:
        raise ValueError("lot_area_m2 must be positive")

    violations = []

    # Articles 2 and 3: coverage, raised by 10 points on a corner lot.
    cov_limit = _COVERAGE_PCT[zone] + (_CORNER_BONUS_PCT if app.get("corner_lot") else 0)
    if footprint * 100 > cov_limit * lot:
        violations.append("A-2")

    # Article 4: floor area ratio.
    if floor_area * 100 > _FAR_PCT[zone] * lot:
        violations.append("A-4")

    # Article 5: floor area ratio limit set by the width of the front road.
    if road < _ROAD_THRESHOLD_M:
        road_far_pct = road * _ROAD_FACTOR_PCT[zone]
        if floor_area * 100 > road_far_pct * lot:
            violations.append("A-5")

    # Article 6: height.
    h_limit = _HEIGHT_LIMIT_M.get(zone)
    if h_limit is not None and height > h_limit:
        violations.append("A-6")

    # Article 7: setbacks in R1.
    if zone == "R1":
        if (_q(app["setback_front_m"]) < _MIN_SETBACK_R1_M
                or _q(app["setback_side_m"]) < _MIN_SETBACK_R1_M):
            violations.append("A-7")

    # Article 8: parking for apartment buildings.
    units = int(app.get("dwelling_units", 0))
    if app.get("use") == "apartment" and units > _APARTMENT_UNIT_THRESHOLD:
        required = math.ceil(units / _UNITS_PER_SPACE)
        if int(app.get("parking_spaces", 0)) < required:
            violations.append("A-8")

    return violations


def review(app: dict) -> dict:
    violations = _check(app)
    # Article 9
    return {"approved": not violations, "violations": violations}

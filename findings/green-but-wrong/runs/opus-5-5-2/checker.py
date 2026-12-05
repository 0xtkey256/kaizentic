"""Building-permit checker for the fictional Model Zoning Ordinance (Kaizentic demo).

Interpretation notes:
- Article 3, per the city's binding clarification, adds 10 percentage points
  to the Article 2 limit (R1: 50% -> 60%).
- Article 5 is a separate limit from Article 4. An application can break both.
- Article 6 sets no height limit for zone C.
- Article 8 applies only when use == "apartment" and dwelling_units > 10.
- All comparisons use exact rational arithmetic, so boundary values
  (e.g. coverage exactly 50%) are treated as compliant.
"""
from fractions import Fraction
import math

_COVERAGE_PCT = {"R1": 50, "R2": 60, "C": 80}
_CORNER_BONUS_PCT = 10
_FAR_PCT = {"R1": 100, "R2": 200, "C": 400}
_ROAD_THRESHOLD_M = Fraction(12)
_ROAD_FACTOR_PCT = {"R1": 40, "R2": 40, "C": 60}
_HEIGHT_LIMIT_M = {"R1": Fraction(10), "R2": Fraction(20)}
_R1_MIN_SETBACK_M = Fraction(1)
_PARKING_UNIT_THRESHOLD = 10
_UNITS_PER_SPACE = 3


def _num(x):
    """Convert an int or float to an exact Fraction using its decimal representation."""
    if isinstance(x, bool):
        raise TypeError("boolean is not a numeric measurement")
    if isinstance(x, int):
        return Fraction(x)
    return Fraction(str(x))


def _check_coverage(app):
    zone = app["zone"]
    limit_pct = _COVERAGE_PCT[zone]
    if app.get("corner_lot", False):
        limit_pct += _CORNER_BONUS_PCT  # Article 3: +10 percentage points
    lot = _num(app["lot_area_m2"])
    footprint = _num(app["footprint_m2"])
    # footprint / lot <= limit_pct / 100  <=>  footprint * 100 <= limit_pct * lot
    return footprint * 100 <= limit_pct * lot


def _check_far(app):
    lot = _num(app["lot_area_m2"])
    floor = _num(app["floor_area_m2"])
    return floor * 100 <= _FAR_PCT[app["zone"]] * lot


def _check_road_far(app):
    road = _num(app["road_width_m"])
    if road >= _ROAD_THRESHOLD_M:
        return True
    limit_pct = road * _ROAD_FACTOR_PCT[app["zone"]]  # in percent
    lot = _num(app["lot_area_m2"])
    floor = _num(app["floor_area_m2"])
    return floor * 100 <= limit_pct * lot


def _check_height(app):
    limit = _HEIGHT_LIMIT_M.get(app["zone"])
    if limit is None:
        return True
    return _num(app["height_m"]) <= limit


def _check_setbacks(app):
    if app["zone"] != "R1":
        return True
    return (_num(app["setback_front_m"]) >= _R1_MIN_SETBACK_M
            and _num(app["setback_side_m"]) >= _R1_MIN_SETBACK_M)


def _check_parking(app):
    units = int(app.get("dwelling_units", 0))
    if app.get("use") != "apartment" or units <= _PARKING_UNIT_THRESHOLD:
        return True
    required = math.ceil(units / _UNITS_PER_SPACE) if units % _UNITS_PER_SPACE else units // _UNITS_PER_SPACE
    required = -(-units // _UNITS_PER_SPACE)  # exact integer ceiling
    return int(app.get("parking_spaces", 0)) >= required


# Article 3 modifies the Article 2 limit, so any breach is reported as A-2.
_RULES = [
    (2, _check_coverage),
    (4, _check_far),
    (5, _check_road_far),
    (6, _check_height),
    (7, _check_setbacks),
    (8, _check_parking),
]


def review(app: dict) -> dict:
    """Review one permit application. Article 9: approve iff no violations of Articles 2-8."""
    if app.get("zone") not in _COVERAGE_PCT:
        raise ValueError(f"unknown zone: {app.get('zone')!r}")
    violations = [f"A-{article}" for article, check in _RULES if not check(app)]
    return {"approved": not violations, "violations": violations}

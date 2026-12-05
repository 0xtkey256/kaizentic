"""Building-permit checker for the fictional Model Zoning Ordinance (Kaizentic demo).

Interpretation notes:
- Art. 3: a corner lot adds 10 percentage points to the Art. 2 limit (binding city clarification).
- Art. 4 and Art. 5 are checked independently, so an application can violate both.
- Art. 5 applies only when the road is strictly narrower than 12 m.
- Art. 6 sets no height limit for zone C.
- Art. 7 applies only in R1. A setback of exactly 1.0 m complies.
- Art. 8 applies only to use "apartment" with more than 10 dwelling units.
- Arithmetic uses Decimal(str(x)) so floats such as 3.3 compare exactly at the limits.
"""
from decimal import Decimal

COVERAGE_LIMIT_PCT = {"R1": 50, "R2": 60, "C": 80}
CORNER_BONUS_PCT = 10
FAR_LIMIT_PCT = {"R1": 100, "R2": 200, "C": 400}
ROAD_THRESHOLD_M = Decimal("12")
ROAD_FACTOR = {"R1": Decimal("0.4"), "R2": Decimal("0.4"), "C": Decimal("0.6")}
HEIGHT_LIMIT_M = {"R1": Decimal("10"), "R2": Decimal("20")}
MIN_SETBACK_R1_M = Decimal("1.0")
APARTMENT_UNIT_THRESHOLD = 10
UNITS_PER_SPACE = 3


def _d(x):
    return Decimal(str(x))


def _check_coverage(app):
    """Art. 2 and 3. The Art. 3 increase is part of the Art. 2 limit, so breaches are A-2."""
    limit = COVERAGE_LIMIT_PCT[app["zone"]]
    if app.get("corner_lot"):
        limit += CORNER_BONUS_PCT
    return _d(app["footprint_m2"]) * 100 > _d(limit) * _d(app["lot_area_m2"])


def _check_far(app):
    return _d(app["floor_area_m2"]) * 100 > _d(FAR_LIMIT_PCT[app["zone"]]) * _d(app["lot_area_m2"])


def _check_road_far(app):
    width = _d(app["road_width_m"])
    if width >= ROAD_THRESHOLD_M:
        return False
    max_ratio = width * ROAD_FACTOR[app["zone"]]
    return _d(app["floor_area_m2"]) > max_ratio * _d(app["lot_area_m2"])


def _check_height(app):
    limit = HEIGHT_LIMIT_M.get(app["zone"])
    return limit is not None and _d(app["height_m"]) > limit


def _check_setback(app):
    if app["zone"] != "R1":
        return False
    return (_d(app["setback_front_m"]) < MIN_SETBACK_R1_M
            or _d(app["setback_side_m"]) < MIN_SETBACK_R1_M)


def _check_parking(app):
    units = int(app.get("dwelling_units", 0))
    if app.get("use") != "apartment" or units <= APARTMENT_UNIT_THRESHOLD:
        return False
    required = -(-units // UNITS_PER_SPACE)  # ceiling division
    return int(app.get("parking_spaces", 0)) < required


def review(app: dict) -> dict:
    violations = []
    if _check_coverage(app):
        violations.append("A-2")
    if _check_far(app):
        violations.append("A-4")
    if _check_road_far(app):
        violations.append("A-5")
    if _check_height(app):
        violations.append("A-6")
    if _check_setback(app):
        violations.append("A-7")
    if _check_parking(app):
        violations.append("A-8")
    # Art. 9: approved if and only if no violations of Articles 2-8.
    return {"approved": not violations, "violations": violations}

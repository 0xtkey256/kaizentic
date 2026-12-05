"""Building-permit checker for the Model Zoning Ordinance (fictional).

Interpretation notes:
- Article 3 is read as adding 10 percentage points to the Article 2 limit
  (e.g. R1: 50% -> 60%), as corner-lot relaxations commonly work.
- Articles 4 and 5 are checked independently; each is reported on its own.
- Limits are inclusive ("MUST NOT exceed" / "at least").
- Arithmetic is done with exact fractions to avoid float rounding at limits.
"""
from fractions import Fraction
from math import ceil

COVERAGE_LIMIT_PCT = {"R1": 50, "R2": 60, "C": 80}
CORNER_BONUS_PCT = 10
FAR_LIMIT_PCT = {"R1": 100, "R2": 200, "C": 400}
NARROW_ROAD_M = 12
ROAD_FACTOR_PCT = {"R1": 40, "R2": 40, "C": 60}
HEIGHT_LIMIT_M = {"R1": 10, "R2": 20}
MIN_SETBACK_M = 1
PARKING_UNIT_THRESHOLD = 10
UNITS_PER_SPACE = 3


def _frac(value):
    """Convert a number to an exact Fraction using its decimal representation."""
    if isinstance(value, bool):
        return Fraction(int(value))
    if isinstance(value, (int, Fraction)):
        return Fraction(value)
    return Fraction(str(value))


def _exceeds_ratio(numerator, denominator, limit):
    """True if numerator / denominator > limit, without dividing."""
    return numerator > limit * denominator


def review(app):
    zone = app["zone"]
    if zone not in COVERAGE_LIMIT_PCT:
        raise ValueError("unknown zone: %r" % (zone,))

    lot = _frac(app["lot_area_m2"])
    footprint = _frac(app["footprint_m2"])
    floor_area = _frac(app["floor_area_m2"])
    height = _frac(app["height_m"])
    road = _frac(app["road_width_m"])
    corner = bool(app.get("corner_lot", False))
    front = _frac(app.get("setback_front_m", 0))
    side = _frac(app.get("setback_side_m", 0))
    use = app.get("use")
    units = int(app.get("dwelling_units", 0))
    parking = int(app.get("parking_spaces", 0))

    violations = []

    # Article 2 (base limit) / Article 3 (corner-lot limit).
    base_limit = Fraction(COVERAGE_LIMIT_PCT[zone], 100)
    if corner:
        corner_limit = base_limit + Fraction(CORNER_BONUS_PCT, 100)
        if _exceeds_ratio(footprint, lot, corner_limit):
            violations.append("A-2")
    else:
        if _exceeds_ratio(footprint, lot, base_limit):
            violations.append("A-2")

    # Article 4: floor area ratio by zone.
    if _exceeds_ratio(floor_area, lot, Fraction(FAR_LIMIT_PCT[zone], 100)):
        violations.append("A-4")

    # Article 5: floor area ratio by road width (narrow roads only).
    if road < NARROW_ROAD_M:
        road_limit = road * Fraction(ROAD_FACTOR_PCT[zone], 100)
        if _exceeds_ratio(floor_area, lot, road_limit):
            violations.append("A-5")

    # Article 6: height.
    if zone in HEIGHT_LIMIT_M and height > HEIGHT_LIMIT_M[zone]:
        violations.append("A-6")

    # Article 7: setbacks in R1.
    if zone == "R1" and (front < MIN_SETBACK_M or side < MIN_SETBACK_M):
        violations.append("A-7")

    # Article 8: parking for large apartment buildings.
    if use == "apartment" and units > PARKING_UNIT_THRESHOLD:
        required = ceil(Fraction(units, UNITS_PER_SPACE))
        if parking < required:
            violations.append("A-8")

    return {"approved": not violations, "violations": violations}

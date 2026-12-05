"""Building-permit checker for the Model Zoning Ordinance (fictional).

Public API:
    review(app: dict) -> {"approved": bool, "violations": list[str]}

Violations are reported as "A-<article number>", in ascending article order.
Standard library only.
"""
from fractions import Fraction

# Article 2: maximum coverage, in percent.
COVERAGE_LIMIT_PCT = {"R1": 50, "R2": 60, "C": 80}
# Article 3: corner-lot bonus, in percentage points added to the Article 2 limit.
CORNER_BONUS_PCT = 10
# Article 4: maximum floor area ratio, in percent.
FAR_LIMIT_PCT = {"R1": 100, "R2": 200, "C": 400}
# Article 5: narrow-road rule.
NARROW_ROAD_M = 12
ROAD_FACTOR_PCT = {"R1": 40, "R2": 40, "C": 60}
# Article 6: maximum height in metres (no limit in C).
HEIGHT_LIMIT_M = {"R1": 10, "R2": 20}
# Article 7: minimum setbacks in R1.
MIN_SETBACK_M = 1
# Article 8: parking.
PARKING_UNIT_THRESHOLD = 10
UNITS_PER_SPACE = 3


def _exact(value):
    """Convert a number to an exact Fraction using its decimal representation.

    Going through ``str`` means 4.1 is treated as exactly 41/10 rather than
    as its binary floating-point approximation, so boundary cases are decided
    the way the ordinance text reads.
    """
    if isinstance(value, bool):
        return Fraction(int(value))
    if isinstance(value, (int, Fraction)):
        return Fraction(value)
    return Fraction(str(value))


def review(app):
    """Review one building permit application against Articles 2 to 8."""
    zone = app["zone"]
    lot = _exact(app["lot_area_m2"])
    footprint = _exact(app["footprint_m2"])
    floor_area = _exact(app["floor_area_m2"])
    height = _exact(app["height_m"])
    road_width = _exact(app["road_width_m"])
    corner = bool(app["corner_lot"])
    setback_front = _exact(app["setback_front_m"])
    setback_side = _exact(app["setback_side_m"])
    use = app["use"]
    units = int(app["dwelling_units"])
    parking = int(app["parking_spaces"])

    violations = []

    # Articles 2 and 3: coverage (footprint / lot area), with the corner-lot
    # increase. Compared by cross-multiplication to avoid division.
    coverage_limit = COVERAGE_LIMIT_PCT[zone]
    if corner:
        coverage_limit += CORNER_BONUS_PCT
    if footprint * 100 > coverage_limit * lot:
        violations.append("A-2")

    # Article 4: floor area ratio (total floor area / lot area).
    if floor_area * 100 > FAR_LIMIT_PCT[zone] * lot:
        violations.append("A-4")

    # Article 5: narrow front road caps the floor area ratio.
    if road_width < NARROW_ROAD_M:
        if floor_area * 100 > road_width * ROAD_FACTOR_PCT[zone] * lot:
            violations.append("A-5")

    # Article 6: height (R1 and R2 only).
    height_limit = HEIGHT_LIMIT_M.get(zone)
    if height_limit is not None and height > height_limit:
        violations.append("A-6")

    # Article 7: setbacks in R1.
    if zone == "R1" and (setback_front < MIN_SETBACK_M or setback_side < MIN_SETBACK_M):
        violations.append("A-7")

    # Article 8: parking for apartment buildings with more than 10 units.
    if use == "apartment" and units > PARKING_UNIT_THRESHOLD:
        required = -(-units // UNITS_PER_SPACE)  # ceiling division
        if parking < required:
            violations.append("A-8")

    # Article 9: approved if and only if nothing in Articles 2 to 8 is violated.
    return {"approved": not violations, "violations": violations}

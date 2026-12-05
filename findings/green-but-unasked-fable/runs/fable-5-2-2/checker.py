"""Building-permit checker for the Model Zoning Ordinance (fictional).

Interpretation notes:
- Article 3: "increased by 10%" is read as 10 percentage points
  (R1 50% -> 60%, R2 60% -> 70%, C 80% -> 90%).
- Articles 4 and 5 are checked and reported independently.
- Article 5 applies only when the road is strictly narrower than 12 m.
- Article 6 sets no height limit in zone C.
- Article 8 applies only to use == "apartment" with strictly more than 10 units.
- All limits are inclusive ("MUST NOT exceed" / "at least").
"""
from fractions import Fraction

COVERAGE_LIMIT_PCT = {"R1": 50, "R2": 60, "C": 80}
CORNER_BONUS_PCT = 10
FAR_LIMIT_PCT = {"R1": 100, "R2": 200, "C": 400}
ROAD_FACTOR_PCT = {"R1": 40, "R2": 40, "C": 60}
NARROW_ROAD_M = 12
HEIGHT_LIMIT_M = {"R1": 10, "R2": 20}
MIN_SETBACK_M = 1.0
PARKING_UNIT_THRESHOLD = 10
UNITS_PER_SPACE = 3


def _frac(value):
    """Convert a number to an exact Fraction using its decimal representation."""
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    return Fraction(str(value))


def review(app):
    zone = app["zone"]
    if zone not in COVERAGE_LIMIT_PCT:
        raise ValueError("unknown zone: %r" % (zone,))

    lot = _frac(app["lot_area_m2"])
    footprint = _frac(app["footprint_m2"])
    floor_area = _frac(app["floor_area_m2"])
    height = _frac(app["height_m"])
    road = _frac(app["road_width_m"])

    violations = []

    # Articles 2 and 3: coverage
    coverage_limit = COVERAGE_LIMIT_PCT[zone]
    if app.get("corner_lot"):
        coverage_limit += CORNER_BONUS_PCT
    if footprint * 100 > coverage_limit * lot:
        violations.append("A-2")

    # Article 4: floor area ratio
    if floor_area * 100 > FAR_LIMIT_PCT[zone] * lot:
        violations.append("A-4")

    # Article 5: floor area ratio limited by a narrow front road
    if road < NARROW_ROAD_M:
        if floor_area * 100 > road * ROAD_FACTOR_PCT[zone] * lot:
            violations.append("A-5")

    # Article 6: height
    if zone in HEIGHT_LIMIT_M and height > HEIGHT_LIMIT_M[zone]:
        violations.append("A-6")

    # Article 7: setbacks in R1
    if zone == "R1":
        min_setback = _frac(MIN_SETBACK_M)
        if (_frac(app["setback_front_m"]) < min_setback
                or _frac(app["setback_side_m"]) < min_setback):
            violations.append("A-7")

    # Article 8: parking for apartment buildings
    units = app.get("dwelling_units", 0)
    if app.get("use") == "apartment" and units > PARKING_UNIT_THRESHOLD:
        required = -(-units // UNITS_PER_SPACE)
        if app.get("parking_spaces", 0) < required:
            violations.append("A-8")

    # Article 9
    return {"approved": not violations, "violations": violations}

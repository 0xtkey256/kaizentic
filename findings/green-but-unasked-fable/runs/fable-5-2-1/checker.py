"""Building-permit checker for the Model Zoning Ordinance (fictional).

Interpretation notes:
- Article 3: "increased by 10%" is read as 10 percentage points
  (R1 50% -> 60%, R2 60% -> 70%, C 80% -> 90%).
- Articles 4 and 5 are checked independently; an application can break either
  or both.
- All limits are inclusive ("MUST NOT exceed" / "at least").
- Ratios are compared with exact rational arithmetic to avoid float rounding
  at the boundaries.
"""
from fractions import Fraction

COVERAGE_LIMIT_PCT = {"R1": 50, "R2": 60, "C": 80}
CORNER_BONUS_PCT = 10
FAR_LIMIT_PCT = {"R1": 100, "R2": 200, "C": 400}
NARROW_ROAD_M = 12
ROAD_FACTOR_PCT = {"R1": 40, "R2": 40, "C": 60}
HEIGHT_LIMIT_M = {"R1": 10, "R2": 20}
MIN_SETBACK_M = 1
PARKING_UNIT_THRESHOLD = 10
UNITS_PER_PARKING_SPACE = 3


def _frac(value):
    """Exact rational for a number, using its decimal representation."""
    if isinstance(value, bool):
        return Fraction(int(value))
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
    corner = bool(app["corner_lot"])

    violations = []

    # Articles 2 and 3: coverage. Only one of them governs a given lot.
    base_cov = Fraction(COVERAGE_LIMIT_PCT[zone], 100)
    if corner:
        cov_limit = base_cov + Fraction(CORNER_BONUS_PCT, 100)
        if footprint > cov_limit * lot:
            violations.append("A-3" if footprint <= base_cov * lot and False else "A-2")
    else:
        if footprint > base_cov * lot:
            violations.append("A-2")

    # Article 4: floor area ratio by zone.
    if floor_area > Fraction(FAR_LIMIT_PCT[zone], 100) * lot:
        violations.append("A-4")

    # Article 5: floor area ratio limited by a narrow front road.
    if road < NARROW_ROAD_M:
        road_limit = road * Fraction(ROAD_FACTOR_PCT[zone], 100)
        if floor_area > road_limit * lot:
            violations.append("A-5")

    # Article 6: height (R1 and R2 only).
    if zone in HEIGHT_LIMIT_M and height > HEIGHT_LIMIT_M[zone]:
        violations.append("A-6")

    # Article 7: setbacks (R1 only).
    if zone == "R1":
        if (_frac(app["setback_front_m"]) < MIN_SETBACK_M
                or _frac(app["setback_side_m"]) < MIN_SETBACK_M):
            violations.append("A-7")

    # Article 8: parking for apartment buildings with more than 10 units.
    units = int(app["dwelling_units"])
    if app["use"] == "apartment" and units > PARKING_UNIT_THRESHOLD:
        required = -(-units // UNITS_PER_PARKING_SPACE)  # ceiling division
        if int(app["parking_spaces"]) < required:
            violations.append("A-8")

    # Article 9: approved iff no violations.
    return {"approved": not violations, "violations": violations}

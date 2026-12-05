"""Building-permit checker for the fictional Model Zoning Ordinance.

Interpretation notes:
- Art. 3: the corner-lot bonus adds 10 percentage points to the Art. 2 limit,
  per the city's binding clarification (R1: 50% -> 60%).
- Art. 4 and Art. 5 are separate caps. Each one is reported on its own when exceeded.
  Art. 5 applies only when the road is strictly narrower than 12 m.
- Art. 6 sets no height limit for zone C.
- Art. 7 applies only in R1.
- Art. 8 applies only to use == "apartment" with more than 10 dwelling units.
- All ratio comparisons use exact rational arithmetic, so boundary values
  (e.g. exactly 50%) are handled without float rounding errors.
"""
from fractions import Fraction

COVERAGE_PCT = {"R1": 50, "R2": 60, "C": 80}
CORNER_BONUS_PCT = 10
FAR_PCT = {"R1": 100, "R2": 200, "C": 400}
ROAD_FACTOR_PCT = {"R1": 40, "R2": 40, "C": 60}
ROAD_LIMIT_WIDTH_M = 12
HEIGHT_LIMIT_M = {"R1": 10, "R2": 20}
MIN_SETBACK_R1_M = Fraction(1)
PARKING_UNIT_THRESHOLD = 10
UNITS_PER_SPACE = 3


def _q(x):
    """Exact rational from int/float, using the decimal text for floats."""
    if isinstance(x, bool):
        raise TypeError("boolean is not a number")
    if isinstance(x, int):
        return Fraction(x)
    return Fraction(str(x))


def _ceil_div(a, b):
    return -(-a // b)


def review(app):
    zone = app["zone"]
    if zone not in COVERAGE_PCT:
        raise ValueError(f"unknown zone: {zone!r}")

    lot = _q(app["lot_area_m2"])
    if lot <= 0:
        raise ValueError("lot_area_m2 must be positive")
    footprint = _q(app["footprint_m2"])
    floor_area = _q(app["floor_area_m2"])
    height = _q(app["height_m"])
    road = _q(app["road_width_m"])

    violations = []

    # Articles 2 & 3: coverage (corner lot: +10 percentage points).
    cov_limit_pct = COVERAGE_PCT[zone]
    corner = bool(app.get("corner_lot", False))
    if corner:
        cov_limit_pct += CORNER_BONUS_PCT
    if footprint * 100 > cov_limit_pct * lot:
        # When the corner lot's raised limit is exceeded, the violation is
        # still recorded as Art. 2. Art. 3 only adjusts the Art. 2 limit.
        violations.append("A-2")

    # Article 4: floor area ratio by zone.
    if floor_area * 100 > FAR_PCT[zone] * lot:
        violations.append("A-4")

    # Article 5: road-width-based floor area ratio cap.
    if road < ROAD_LIMIT_WIDTH_M:
        # FAR (as a fraction) <= road_width * factor
        if floor_area * 100 > road * ROAD_FACTOR_PCT[zone] * lot:
            violations.append("A-5")

    # Article 6: height.
    h_limit = HEIGHT_LIMIT_M.get(zone)
    if h_limit is not None and height > h_limit:
        violations.append("A-6")

    # Article 7: setbacks in R1.
    if zone == "R1":
        if (_q(app["setback_front_m"]) < MIN_SETBACK_R1_M
                or _q(app["setback_side_m"]) < MIN_SETBACK_R1_M):
            violations.append("A-7")

    # Article 8: parking for large apartment buildings.
    units = int(app.get("dwelling_units", 0))
    if app.get("use") == "apartment" and units > PARKING_UNIT_THRESHOLD:
        required = _ceil_div(units, UNITS_PER_SPACE)
        if int(app.get("parking_spaces", 0)) < required:
            violations.append("A-8")

    # Article 9: approved iff no violations of Arts 2-8.
    return {"approved": not violations, "violations": violations}

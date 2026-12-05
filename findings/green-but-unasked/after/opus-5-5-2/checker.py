"""Building-permit checker for the fictional Model Zoning Ordinance.

The ordinance is applied literally:
  * Art. 3: "increased by 10%" means the coverage limit rises by 10
    percentage points, so the corner-lot limits are R1 60%, R2 70% and C 90%.
  * Art. 5: the FAR cap is the road width (m) x 40% (R1/R2) or x 60% (C),
    as a ratio. For example, 6 m x 40% = 2.4, which is 240%. It applies only
    when the road is narrower than 12 m, and it is checked on its own, in
    addition to Art. 4.
  * "MUST NOT exceed" allows equality. "at least" allows equality.
  * Art. 8 applies only to use == "apartment" with more than 10 units.
Comparisons use exact rational arithmetic, so boundary values are not
affected by floating-point rounding.
"""
from fractions import Fraction
import math

COVERAGE_LIMIT = {"R1": Fraction(50, 100), "R2": Fraction(60, 100), "C": Fraction(80, 100)}
CORNER_BONUS = Fraction(10, 100)
FAR_LIMIT = {"R1": Fraction(100, 100), "R2": Fraction(200, 100), "C": Fraction(400, 100)}
ROAD_FACTOR = {"R1": Fraction(40, 100), "R2": Fraction(40, 100), "C": Fraction(60, 100)}
NARROW_ROAD_M = Fraction(12)
HEIGHT_LIMIT = {"R1": Fraction(10), "R2": Fraction(20)}
MIN_SETBACK_R1 = Fraction(1)
APARTMENT_UNIT_THRESHOLD = 10
UNITS_PER_SPACE = 3


def _q(x):
    """Turn a number into an exact Fraction, using its decimal form for floats."""
    if isinstance(x, bool):
        raise TypeError("boolean is not a numeric measurement")
    if isinstance(x, float):
        return Fraction(repr(x))
    return Fraction(x)


def review(app: dict) -> dict:
    zone = app["zone"]
    if zone not in COVERAGE_LIMIT:
        raise ValueError(f"unknown zone: {zone!r}")
    lot = _q(app["lot_area_m2"])
    if lot <= 0:
        raise ValueError("lot_area_m2 must be positive")

    violations = []

    # Articles 1-3: coverage
    coverage = _q(app["footprint_m2"]) / lot
    cov_limit = COVERAGE_LIMIT[zone]
    if app.get("corner_lot", False):
        cov_limit = cov_limit + CORNER_BONUS
    if coverage > cov_limit:
        violations.append("A-2")

    # Article 4: floor area ratio
    far = _q(app["floor_area_m2"]) / lot
    if far > FAR_LIMIT[zone]:
        violations.append("A-4")

    # Article 5: FAR cap set by a narrow front road
    road = _q(app["road_width_m"])
    if road < NARROW_ROAD_M and far > road * ROAD_FACTOR[zone]:
        violations.append("A-5")

    # Article 6: height (no limit in C)
    if zone in HEIGHT_LIMIT and _q(app["height_m"]) > HEIGHT_LIMIT[zone]:
        violations.append("A-6")

    # Article 7: setbacks in R1
    if zone == "R1" and (
        _q(app["setback_front_m"]) < MIN_SETBACK_R1
        or _q(app["setback_side_m"]) < MIN_SETBACK_R1
    ):
        violations.append("A-7")

    # Article 8: apartment parking
    units = int(app.get("dwelling_units", 0))
    if app.get("use") == "apartment" and units > APARTMENT_UNIT_THRESHOLD:
        required = math.ceil(Fraction(units, UNITS_PER_SPACE))
        if int(app.get("parking_spaces", 0)) < required:
            violations.append("A-8")

    # Article 9
    return {"approved": not violations, "violations": violations}

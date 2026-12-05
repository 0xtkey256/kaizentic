"""Building-permit checker for the fictional Model Zoning Ordinance.

Exact (decimal) arithmetic is used for all ratio comparisons so that
boundary values (e.g. exactly 50% coverage) are judged correctly.

Interpretation notes:
- Article 3: on a corner lot the Article 2 coverage limit is raised by
  10 percentage points (50% -> 60%, 60% -> 70%, 80% -> 90%). Exceeding the
  raised limit is reported as a violation of Article 2, the article that
  sets the limit.
- Article 5 is an additional, independent FAR cap. Articles 4 and 5 are
  checked separately, so one application can break both.
- Article 6 sets no height limit for zone C.
- Article 8 applies only to use == "apartment" with more than 10 units.
"""

from decimal import Decimal
import math

COVERAGE_LIMIT_PCT = {"R1": 50, "R2": 60, "C": 80}
CORNER_BONUS_PCT = 10
FAR_LIMIT_PCT = {"R1": 100, "R2": 200, "C": 400}
ROAD_THRESHOLD_M = Decimal("12")
ROAD_FACTOR_PCT = {"R1": 40, "R2": 40, "C": 60}
HEIGHT_LIMIT_M = {"R1": Decimal("10"), "R2": Decimal("20")}
MIN_SETBACK_M = Decimal("1.0")
APARTMENT_UNIT_THRESHOLD = 10
UNITS_PER_SPACE = 3


def _d(x):
    """Convert a number to an exact Decimal, using its decimal text."""
    return Decimal(str(x))


def review(app):
    zone = app["zone"]
    lot = _d(app["lot_area_m2"])
    footprint = _d(app["footprint_m2"])
    floor_area = _d(app["floor_area_m2"])
    height = _d(app["height_m"])
    road = _d(app["road_width_m"])
    corner = bool(app.get("corner_lot", False))
    front = _d(app["setback_front_m"])
    side = _d(app["setback_side_m"])
    use = app["use"]
    units = int(app.get("dwelling_units", 0))
    parking = int(app.get("parking_spaces", 0))

    violations = []

    # Articles 2 and 3: coverage = footprint / lot <= limit%.
    cov_limit = COVERAGE_LIMIT_PCT[zone] + (CORNER_BONUS_PCT if corner else 0)
    if footprint * 100 > cov_limit * lot:
        violations.append("A-2")

    # Article 4: FAR = floor_area / lot <= limit%.
    if floor_area * 100 > FAR_LIMIT_PCT[zone] * lot:
        violations.append("A-4")

    # Article 5: narrow front road caps FAR at road_width * factor%.
    if road < ROAD_THRESHOLD_M:
        cap_pct = road * ROAD_FACTOR_PCT[zone]
        if floor_area * 100 > cap_pct * lot:
            violations.append("A-5")

    # Article 6: height limit in R1 and R2.
    limit = HEIGHT_LIMIT_M.get(zone)
    if limit is not None and height > limit:
        violations.append("A-6")

    # Article 7: R1 setbacks.
    if zone == "R1" and (front < MIN_SETBACK_M or side < MIN_SETBACK_M):
        violations.append("A-7")

    # Article 8: apartment parking.
    if use == "apartment" and units > APARTMENT_UNIT_THRESHOLD:
        required = math.ceil(units / UNITS_PER_SPACE)
        if parking < required:
            violations.append("A-8")

    # Article 9: approved iff no violation of Articles 2-8.
    return {"approved": not violations, "violations": violations}

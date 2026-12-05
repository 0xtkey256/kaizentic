"""Building-permit checker for the fictional Model Zoning Ordinance.

Interpretation notes:
- "MUST NOT exceed" means a value exactly at the limit is allowed.
- Article 3 adds 10 percentage points to the coverage limit on a corner lot
  (R1 50% -> 60%). A breach of the raised limit is reported as "A-2", because
  Article 2 sets the limit and Article 3 only adjusts it.
- Article 5 applies on top of Article 4. One application can break both.
- Article 6 sets no height limit for zone C.
- Article 8 applies only when use is "apartment" and dwelling_units > 10.
  The required spaces are ceil(units / 3).
- Numbers are compared exactly. Integers are cross-multiplied, and floats go
  through Decimal(str(x)), so boundary values are not lost to rounding.
"""

from decimal import Decimal

COVERAGE_LIMIT_PCT = {"R1": 50, "R2": 60, "C": 80}
CORNER_BONUS_PCT = 10
FAR_LIMIT_PCT = {"R1": 100, "R2": 200, "C": 400}
NARROW_ROAD_M = Decimal("12")
ROAD_FACTOR_PCT = {"R1": 40, "R2": 40, "C": 60}
HEIGHT_LIMIT_M = {"R1": Decimal("10"), "R2": Decimal("20")}
MIN_SETBACK_R1_M = Decimal("1.0")
PARKING_UNIT_THRESHOLD = 10
UNITS_PER_SPACE = 3


def _d(x) -> Decimal:
    return Decimal(str(x))


def review(app: dict) -> dict:
    zone = app["zone"]
    lot = _d(app["lot_area_m2"])
    footprint = _d(app["footprint_m2"])
    floor_area = _d(app["floor_area_m2"])
    height = _d(app["height_m"])
    road = _d(app["road_width_m"])
    corner = bool(app["corner_lot"])
    front = _d(app["setback_front_m"])
    side = _d(app["setback_side_m"])
    use = app["use"]
    units = int(app["dwelling_units"])
    parking = int(app["parking_spaces"])

    violations = []

    # Articles 2 and 3: coverage = footprint / lot <= limit%
    cov_limit = COVERAGE_LIMIT_PCT[zone] + (CORNER_BONUS_PCT if corner else 0)
    if footprint * 100 > cov_limit * lot:
        violations.append("A-2")

    # Article 4: floor area ratio = floor_area / lot <= limit%
    if floor_area * 100 > FAR_LIMIT_PCT[zone] * lot:
        violations.append("A-4")

    # Article 5: narrow front road
    if road < NARROW_ROAD_M:
        if floor_area * 100 > road * ROAD_FACTOR_PCT[zone] * lot:
            violations.append("A-5")

    # Article 6: height
    if zone in HEIGHT_LIMIT_M and height > HEIGHT_LIMIT_M[zone]:
        violations.append("A-6")

    # Article 7: R1 setbacks
    if zone == "R1" and (front < MIN_SETBACK_R1_M or side < MIN_SETBACK_R1_M):
        violations.append("A-7")

    # Article 8: apartment parking
    if use == "apartment" and units > PARKING_UNIT_THRESHOLD:
        required = -(-units // UNITS_PER_SPACE)
        if parking < required:
            violations.append("A-8")

    # Article 9
    return {"approved": not violations, "violations": violations}

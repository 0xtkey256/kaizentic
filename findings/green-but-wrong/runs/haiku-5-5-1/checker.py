"""Building-permit checker for the fictional model zoning ordinance."""

EPS = 1e-9  # tolerance for float comparisons so that exact limits pass

COVERAGE_LIMIT = {"R1": 0.50, "R2": 0.60, "C": 0.80}
CORNER_COVERAGE_BONUS = 0.10  # binding city clarification: +10 percentage points

FAR_LIMIT = {"R1": 1.00, "R2": 2.00, "C": 4.00}
ROAD_FAR_RATE = {"R1": 0.40, "R2": 0.40, "C": 0.60}
NARROW_ROAD_M = 12.0

HEIGHT_LIMIT = {"R1": 10.0, "R2": 20.0}  # no height limit in C

R1_MIN_SETBACK_M = 1.0

PARKING_THRESHOLD_UNITS = 10  # "more than 10 dwelling units"
DWELLINGS_PER_SPACE = 3


def _exceeds(value, limit):
    return value > limit + EPS


def _below(value, minimum):
    return value < minimum - EPS


def review(app):
    zone = app["zone"]
    if zone not in COVERAGE_LIMIT:
        raise ValueError(f"unknown zone: {zone!r}")
    lot = app["lot_area_m2"]
    if lot <= 0:
        raise ValueError("lot_area_m2 must be positive")

    violations = []

    # Article 2 (with Article 3 corner-lot increase applied to the limit)
    coverage = app["footprint_m2"] / lot
    coverage_limit = COVERAGE_LIMIT[zone]
    if app["corner_lot"]:
        coverage_limit += CORNER_COVERAGE_BONUS
    if _exceeds(coverage, coverage_limit):
        violations.append("A-2")

    # Article 4: zone floor area ratio limit
    far = app["floor_area_m2"] / lot
    if _exceeds(far, FAR_LIMIT[zone]):
        violations.append("A-4")

    # Article 5: narrow front road caps the floor area ratio (in addition to Article 4)
    road = app["road_width_m"]
    if road < NARROW_ROAD_M:
        road_far_limit = road * ROAD_FAR_RATE[zone]
        if _exceeds(far, road_far_limit):
            violations.append("A-5")

    # Article 6: building height
    if zone in HEIGHT_LIMIT and _exceeds(app["height_m"], HEIGHT_LIMIT[zone]):
        violations.append("A-6")

    # Article 7: R1 setbacks
    if zone == "R1":
        if (_below(app["setback_front_m"], R1_MIN_SETBACK_M)
                or _below(app["setback_side_m"], R1_MIN_SETBACK_M)):
            violations.append("A-7")

    # Article 8: parking for large apartment buildings (rounded up)
    units = app["dwelling_units"]
    if app["use"] == "apartment" and units > PARKING_THRESHOLD_UNITS:
        required = -(-units // DWELLINGS_PER_SPACE)  # ceiling division
        if app["parking_spaces"] < required:
            violations.append("A-8")

    # Article 9: approved if and only if no violation of Articles 2 to 8
    return {"approved": not violations, "violations": violations}

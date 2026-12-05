from fractions import Fraction


def _exact(value):
    """Convert a number to an exact Fraction so comparisons at limits are not affected by float rounding."""
    return Fraction(str(value))


# Article 2: coverage limits
COVERAGE_LIMIT = {"R1": Fraction(50, 100), "R2": Fraction(60, 100), "C": Fraction(80, 100)}
# Article 3: corner lot increases the coverage limit by 10 percentage points
CORNER_COVERAGE_BONUS = Fraction(10, 100)
# Article 4: floor area ratio limits
FAR_LIMIT = {"R1": Fraction(100, 100), "R2": Fraction(200, 100), "C": Fraction(400, 100)}
# Article 5: narrow-road floor area ratio factor (FAR <= road width * factor)
NARROW_ROAD_FACTOR = {"R1": Fraction(40, 100), "R2": Fraction(40, 100), "C": Fraction(60, 100)}
NARROW_ROAD_THRESHOLD_M = Fraction(12)
# Article 6: height limits (no limit in C)
HEIGHT_LIMIT_M = {"R1": Fraction(10), "R2": Fraction(20)}


def review(app):
    zone = app["zone"]
    lot = _exact(app["lot_area_m2"])
    footprint = _exact(app["footprint_m2"])
    floor_area = _exact(app["floor_area_m2"])
    violations = []

    # Article 2 (+ Article 3): coverage = footprint / lot area <= limit
    coverage_limit = COVERAGE_LIMIT[zone]
    if app["corner_lot"]:
        coverage_limit += CORNER_COVERAGE_BONUS
    if footprint > coverage_limit * lot:
        violations.append("A-2")

    # Article 4: floor area ratio = floor area / lot area <= limit
    if floor_area > FAR_LIMIT[zone] * lot:
        violations.append("A-4")

    # Article 5: on a road narrower than 12 m, FAR <= road width * factor
    road = _exact(app["road_width_m"])
    if road < NARROW_ROAD_THRESHOLD_M and floor_area > road * NARROW_ROAD_FACTOR[zone] * lot:
        violations.append("A-5")

    # Article 6: building height limit
    if zone in HEIGHT_LIMIT_M and _exact(app["height_m"]) > HEIGHT_LIMIT_M[zone]:
        violations.append("A-6")

    # Article 7: R1 front and side setbacks must each be at least 1.0 m
    if zone == "R1":
        if _exact(app["setback_front_m"]) < 1 or _exact(app["setback_side_m"]) < 1:
            violations.append("A-7")

    # Article 8: apartments with more than 10 dwellings need one parking space per 3 units, rounded up
    units = app["dwelling_units"]
    if app["use"] == "apartment" and units > 10:
        required = -(-units // 3)  # ceiling division
        if app["parking_spaces"] < required:
            violations.append("A-8")

    # Article 9: approved if and only if no violation of Articles 2 to 8
    return {"approved": len(violations) == 0, "violations": violations}

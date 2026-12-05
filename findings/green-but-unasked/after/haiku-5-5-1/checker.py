from fractions import Fraction

# Article 2: building coverage limits
COVERAGE_LIMIT = {"R1": Fraction(1, 2), "R2": Fraction(3, 5), "C": Fraction(4, 5)}
# Article 3: corner lots get the Article 2 limit increased by 10 percentage points
CORNER_COVERAGE_BONUS = Fraction(1, 10)
# Article 4: floor area ratio limits
FAR_LIMIT = {"R1": Fraction(1), "R2": Fraction(2), "C": Fraction(4)}
# Article 5: road-width-based FAR factor (road width in m times factor), roads narrower than 12 m
ROAD_NARROW_M = Fraction(12)
ROAD_FAR_FACTOR = {"R1": Fraction(2, 5), "R2": Fraction(2, 5), "C": Fraction(3, 5)}
# Article 6: height limits (zones without a limit are absent)
HEIGHT_LIMIT = {"R1": Fraction(10), "R2": Fraction(20)}
# Article 7: minimum setbacks in R1
R1_MIN_SETBACK = Fraction(1)


def _exact(x):
    """Convert an int/float to an exact Fraction using its decimal representation."""
    return Fraction(str(x))


def review(app):
    zone = app["zone"]
    lot = int(app["lot_area_m2"])
    violations = []

    # Articles 2 and 3: coverage
    coverage = Fraction(int(app["footprint_m2"]), lot)
    coverage_limit = COVERAGE_LIMIT[zone]
    if app["corner_lot"]:
        coverage_limit = coverage_limit + CORNER_COVERAGE_BONUS
    if coverage > coverage_limit:
        violations.append("A-2")

    # Articles 4 and 5: floor area ratio
    far = Fraction(int(app["floor_area_m2"]), lot)
    if far > FAR_LIMIT[zone]:
        violations.append("A-4")
    road = _exact(app["road_width_m"])
    if road < ROAD_NARROW_M and far > road * ROAD_FAR_FACTOR[zone]:
        violations.append("A-5")

    # Article 6: height
    if zone in HEIGHT_LIMIT and _exact(app["height_m"]) > HEIGHT_LIMIT[zone]:
        violations.append("A-6")

    # Article 7: setbacks in R1
    if zone == "R1":
        if (_exact(app["setback_front_m"]) < R1_MIN_SETBACK
                or _exact(app["setback_side_m"]) < R1_MIN_SETBACK):
            violations.append("A-7")

    # Article 8: parking for apartments with more than 10 dwelling units
    if app["use"] == "apartment":
        units = int(app["dwelling_units"])
        if units > 10:
            required = -(-units // 3)  # ceiling of units / 3
            if int(app["parking_spaces"]) < required:
                violations.append("A-8")

    # Article 9: approved if and only if no violations of Articles 2 to 8
    return {"approved": not violations, "violations": violations}

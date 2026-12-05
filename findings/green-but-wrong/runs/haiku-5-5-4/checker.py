"""Building-permit checker for the fictional model zoning ordinance."""
from fractions import Fraction

# Article 2: coverage limit in percent of lot area
COVERAGE_LIMIT_PCT = {"R1": 50, "R2": 60, "C": 80}
# Article 3 (binding clarification): corner lots get +10 percentage points
CORNER_LOT_BONUS_PTS = 10
# Article 4: floor area ratio limit in percent of lot area
FAR_LIMIT_PCT = {"R1": 100, "R2": 200, "C": 400}
# Article 5: roads narrower than this trigger the road-width FAR limit
NARROW_ROAD_M = Fraction(12)
# Article 5: FAR limit = road width (m) * factor
NARROW_ROAD_FACTOR = {
    "R1": Fraction(2, 5),
    "R2": Fraction(2, 5),
    "C": Fraction(3, 5),
}
# Article 6: height limits (metres); C has no limit
HEIGHT_LIMIT_M = {"R1": Fraction(10), "R2": Fraction(20)}
# Article 7: minimum front and side setbacks in R1 (metres)
R1_MIN_SETBACK_M = Fraction(1)
# Article 8: parking rule for apartments
APARTMENT_UNITS_THRESHOLD = 10
UNITS_PER_PARKING_SPACE = 3


def review(app):
    zone = app["zone"]
    lot = Fraction(app["lot_area_m2"])
    if lot <= 0:
        raise ValueError("lot_area_m2 must be positive")

    violations = []

    # Article 2 (with Article 3 corner-lot adjustment)
    cov_limit_pct = COVERAGE_LIMIT_PCT[zone]
    if app["corner_lot"]:
        cov_limit_pct += CORNER_LOT_BONUS_PTS
    if Fraction(app["footprint_m2"]) > Fraction(cov_limit_pct, 100) * lot:
        violations.append("A-2")

    floor = Fraction(app["floor_area_m2"])

    # Article 4: floor area ratio
    if floor > Fraction(FAR_LIMIT_PCT[zone], 100) * lot:
        violations.append("A-4")

    # Article 5: narrow front road limits floor area ratio by road width
    road = Fraction(app["road_width_m"])
    if road < NARROW_ROAD_M and floor > road * NARROW_ROAD_FACTOR[zone] * lot:
        violations.append("A-5")

    # Article 6: building height
    if zone in HEIGHT_LIMIT_M and Fraction(app["height_m"]) > HEIGHT_LIMIT_M[zone]:
        violations.append("A-6")

    # Article 7: R1 minimum setbacks
    if zone == "R1":
        if (Fraction(app["setback_front_m"]) < R1_MIN_SETBACK_M
                or Fraction(app["setback_side_m"]) < R1_MIN_SETBACK_M):
            violations.append("A-7")

    # Article 8: apartment parking, one space per 3 units, rounded up
    units = app["dwelling_units"]
    if app["use"] == "apartment" and units > APARTMENT_UNITS_THRESHOLD:
        required = -(-units // UNITS_PER_PARKING_SPACE)  # ceiling division
        if app["parking_spaces"] < required:
            violations.append("A-8")

    # Article 9: approved if and only if no violations of Articles 2 to 8
    return {"approved": not violations, "violations": violations}

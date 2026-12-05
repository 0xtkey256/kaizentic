"""Building-permit checker for the Model Zoning Ordinance (fictional)."""

import math
from fractions import Fraction

# Article 2: coverage limit in percent (footprint / lot area)
COVERAGE_LIMIT_PCT = {"R1": 50, "R2": 60, "C": 80}
# Article 3 as clarified by the city: corner lots get +10 percentage points
CORNER_COVERAGE_BONUS_PCT = 10

# Article 4: floor area ratio limit in percent (floor area / lot area)
FAR_LIMIT_PCT = {"R1": 100, "R2": 200, "C": 400}

# Article 5: narrow-road FAR limit = road width (m) * factor
NARROW_ROAD_M = 12
ROAD_FAR_FACTOR = {
    "R1": Fraction(40, 100),
    "R2": Fraction(40, 100),
    "C": Fraction(60, 100),
}

# Article 6: height limit in metres (None means no limit)
HEIGHT_LIMIT_M = {"R1": 10, "R2": 20, "C": None}

# Article 7: minimum front and side setbacks in R1 (m)
R1_MIN_SETBACK_M = 1.0

# Article 8: apartments with more than 10 dwellings need 1 space per 3 dwellings
PARKING_THRESHOLD_UNITS = 10
DWELLINGS_PER_SPACE = 3


def _exact(value):
    """Convert a number to an exact Fraction, avoiding float rounding errors."""
    return Fraction(str(value))


def review(app):
    zone = app["zone"]
    lot = app["lot_area_m2"]
    violations = []

    # Article 2: coverage (with Article 3 corner-lot adjustment)
    cov_limit = COVERAGE_LIMIT_PCT[zone]
    if app["corner_lot"]:
        cov_limit += CORNER_COVERAGE_BONUS_PCT
    if app["footprint_m2"] * 100 > cov_limit * lot:
        violations.append("A-2")

    # Article 4: floor area ratio
    if app["floor_area_m2"] * 100 > FAR_LIMIT_PCT[zone] * lot:
        violations.append("A-4")

    # Article 5: narrow front road limits the floor area ratio further
    road = _exact(app["road_width_m"])
    if road < NARROW_ROAD_M:
        far = Fraction(app["floor_area_m2"], lot)
        if far > road * ROAD_FAR_FACTOR[zone]:
            violations.append("A-5")

    # Article 6: building height
    height_limit = HEIGHT_LIMIT_M[zone]
    if height_limit is not None and app["height_m"] > height_limit:
        violations.append("A-6")

    # Article 7: minimum setbacks in R1
    if zone == "R1" and (
        app["setback_front_m"] < R1_MIN_SETBACK_M
        or app["setback_side_m"] < R1_MIN_SETBACK_M
    ):
        violations.append("A-7")

    # Article 8: parking for apartment buildings
    units = app["dwelling_units"]
    if app["use"] == "apartment" and units > PARKING_THRESHOLD_UNITS:
        required = math.ceil(units / DWELLINGS_PER_SPACE)
        if app["parking_spaces"] < required:
            violations.append("A-8")

    # Article 9: approved if and only if no violation of Articles 2 to 8
    return {"approved": not violations, "violations": violations}

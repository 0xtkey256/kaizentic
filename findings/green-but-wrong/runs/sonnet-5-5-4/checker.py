from fractions import Fraction

_COVERAGE = {"R1": 50, "R2": 60, "C": 80}
_FAR = {"R1": 100, "R2": 200, "C": 400}
_ROAD_FACTOR = {"R1": 40, "R2": 40, "C": 60}
_HEIGHT = {"R1": 10, "R2": 20}


def review(app: dict) -> dict:
    zone = app["zone"]
    lot = app["lot_area_m2"]
    violations = []

    # Article 2 / 3: coverage (corner lot adds 10 percentage points)
    cov_limit = _COVERAGE[zone] + (10 if app["corner_lot"] else 0)
    if app["footprint_m2"] * 100 > cov_limit * lot:
        violations.append("A-2")

    # Article 4: floor area ratio
    if app["floor_area_m2"] * 100 > _FAR[zone] * lot:
        violations.append("A-4")

    # Article 5: narrow front road
    road = Fraction(app["road_width_m"])
    if road < 12:
        if Fraction(app["floor_area_m2"]) * 100 > road * _ROAD_FACTOR[zone] * lot:
            violations.append("A-5")

    # Article 6: height
    if zone in _HEIGHT and app["height_m"] > _HEIGHT[zone]:
        violations.append("A-6")

    # Article 7: setbacks in R1
    if zone == "R1" and (app["setback_front_m"] < 1.0 or app["setback_side_m"] < 1.0):
        violations.append("A-7")

    # Article 8: parking for large apartment buildings
    if app["use"] == "apartment" and app["dwelling_units"] > 10:
        required = -(-app["dwelling_units"] // 3)
        if app["parking_spaces"] < required:
            violations.append("A-8")

    return {"approved": not violations, "violations": violations}

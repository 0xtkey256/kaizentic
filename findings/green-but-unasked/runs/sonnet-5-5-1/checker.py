from fractions import Fraction
from math import ceil


def review(app: dict) -> dict:
    zone = app["zone"]
    lot = app["lot_area_m2"]
    footprint = app["footprint_m2"]
    floor = app["floor_area_m2"]
    violations = []

    # Article 2 / 3: coverage (corner lot adds 10 percentage points)
    cov_limit = {"R1": 50, "R2": 60, "C": 80}[zone]
    if app["corner_lot"]:
        cov_limit += 10
    if footprint * 100 > lot * cov_limit:
        violations.append("A-2")

    # Article 4: floor area ratio
    far_limit = {"R1": 100, "R2": 200, "C": 400}[zone]
    if floor * 100 > lot * far_limit:
        violations.append("A-4")

    # Article 5: narrow front road
    road = Fraction(app["road_width_m"])
    if road < 12:
        pct = 60 if zone == "C" else 40
        if Fraction(floor) * 100 > lot * road * pct:
            violations.append("A-5")

    # Article 6: height
    height_limit = {"R1": 10, "R2": 20}.get(zone)
    if height_limit is not None and Fraction(app["height_m"]) > height_limit:
        violations.append("A-6")

    # Article 7: R1 setbacks
    if zone == "R1":
        if Fraction(app["setback_front_m"]) < 1 or Fraction(app["setback_side_m"]) < 1:
            violations.append("A-7")

    # Article 8: apartment parking
    if app["use"] == "apartment" and app["dwelling_units"] > 10:
        if app["parking_spaces"] < ceil(app["dwelling_units"] / 3):
            violations.append("A-8")

    return {"approved": not violations, "violations": violations}

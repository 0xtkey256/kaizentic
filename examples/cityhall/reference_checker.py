"""Reference permit checker: a careful, integer-arithmetic reading of ordinance.md.

Used only to validate properties: a property that fails on this file is itself wrong,
or exposes an ambiguity that belongs in the Andon inbox. Article 3 follows the human
decision "+10 percentage points".
"""
import math

COVERAGE = {"R1": 50, "R2": 60, "C": 80}
FAR = {"R1": 100, "R2": 200, "C": 400}
ROAD_K = {"R1": 40, "R2": 40, "C": 60}
HEIGHT = {"R1": 10.0, "R2": 20.0}


def review(app):
    v = []
    lot = app["lot_area_m2"]
    cov = COVERAGE[app["zone"]] + (10 if app["corner_lot"] else 0)
    if app["footprint_m2"] * 100 > cov * lot:
        v.append("A-2")
    if app["floor_area_m2"] * 100 > FAR[app["zone"]] * lot:
        v.append("A-4")
    if app["road_width_m"] < 12 and app["floor_area_m2"] * 100 > app["road_width_m"] * ROAD_K[app["zone"]] * lot:
        v.append("A-5")
    if app["zone"] in HEIGHT and app["height_m"] > HEIGHT[app["zone"]]:
        v.append("A-6")
    if app["zone"] == "R1" and min(app["setback_front_m"], app["setback_side_m"]) < 1.0:
        v.append("A-7")
    if (app["use"] == "apartment" and app["dwelling_units"] > 10
            and app["parking_spaces"] < math.ceil(app["dwelling_units"] / 3)):
        v.append("A-8")
    return {"approved": not v, "violations": v}

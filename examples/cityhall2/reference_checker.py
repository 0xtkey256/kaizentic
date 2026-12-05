"""Reference permit checker for Ordinance II: a careful, exact-arithmetic reading of ordinance.md.

Used only to validate generated properties: a property that fails on this file is itself wrong, or
exposes an ambiguity that belongs in the Andon inbox.
"""
import math
from fractions import Fraction as F

COVERAGE = {"R1": 50, "R2": 60, "C": 80}
FAR = {"R1": 100, "R2": 200, "C": 400}
ROAD_K = {"R1": 40, "R2": 40, "C": 60}
HEIGHT = {"R1": 10.0, "R2": 20.0}


def counted_floor_area(app):
    """Article 1: basement deduction capped at one third of the total floor area."""
    total = F(app["floor_area_m2"])
    return total - min(F(app["basement_floor_area_m2"]), total / 3)


def coverage_limit(app):
    """Articles 2-4, in percent; None means no limit."""
    fire = app["fire_district"] and app["fireproof"]
    if fire and app["zone"] == "C":
        return None
    return COVERAGE[app["zone"]] + (10 if app["corner_lot"] else 0) + (10 if fire else 0)


def affordable_bonus(app):
    """Article 7: at least 20% of the units (rounded up to a whole unit) are affordable."""
    u = app["dwelling_units"]
    return (app["use"] == "apartment" and app["zone"] in ("R2", "C") and u > 0
            and app["affordable_units"] >= math.ceil(F(u * 20, 100)))


def review(app):
    v = []
    lot = app["lot_area_m2"]
    counted = counted_floor_area(app)
    cov = coverage_limit(app)
    if cov is not None and app["footprint_m2"] * 100 > cov * lot:
        v.append("A-2")
    far = F(FAR[app["zone"]]) * (F(5, 4) if affordable_bonus(app) else 1)
    if counted * 100 > far * lot:
        v.append("A-5")
    if app["road_width_m"] < 12:
        width = F(math.floor(F(app["road_width_m"]) * 2), 2)       # rounded down to 0.5 m
        if counted * 100 > width * ROAD_K[app["zone"]] * lot:
            v.append("A-6")
    limit = HEIGHT.get(app["zone"])
    if app["historic_district"]:
        limit = 12.0 if limit is None else min(limit, 12.0)
    if limit is not None and app["height_m"] > limit:
        v.append("A-8")
    if app["zone"] == "R1" and (app["setback_front_m"] < 1.0
                                or (app["setback_side_m"] < 1.0 and not app["corner_lot"])):
        v.append("A-9")
    short = False
    if app["use"] == "apartment" and app["dwelling_units"] > 10:
        units = F(app["dwelling_units"] - app["affordable_units"]) + F(app["affordable_units"], 2)
        short |= app["parking_spaces"] < math.ceil(units / 3)
    if app["use"] in ("shop", "office") and app["floor_area_m2"] > 200:
        short |= app["parking_spaces"] < math.ceil(F(app["floor_area_m2"] - 200, 50))
    if short:
        v.append("A-10")
    return {"approved": not v, "violations": v}

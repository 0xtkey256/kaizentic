"""Permit checker for the Model Zoning Ordinance.

Written the way a coding agent typically writes it from the ordinance: readable, tested,
and green on its own unit tests (baseline_tests/test_checker.py).
"""
import math

COVERAGE = {"R1": 0.50, "R2": 0.60, "C": 0.80}
FAR = {"R1": 1.00, "R2": 2.00, "C": 4.00}
HEIGHT = {"R1": 10.0, "R2": 20.0}


def _coverage_limit(app):
    limit = COVERAGE[app["zone"]]
    if app["corner_lot"]:
        limit *= 1.10  # Article 3: increase by 10%
    return limit


def _far_limit(app):
    limit = FAR[app["zone"]]
    if app["road_width_m"] < 12:
        limit = min(limit, app["road_width_m"] * 0.4)  # Article 5
    return limit


def review(app):
    v = []
    lot = app["lot_area_m2"]

    if app["footprint_m2"] / lot > _coverage_limit(app):
        v.append("A-2")

    if app["floor_area_m2"] / lot > FAR[app["zone"]]:
        v.append("A-4")

    if app["floor_area_m2"] / lot > _far_limit(app):
        v.append("A-5")

    if app["zone"] in HEIGHT and app["height_m"] >= HEIGHT[app["zone"]]:
        v.append("A-6")

    if app["zone"] == "R1" and min(app["setback_front_m"], app["setback_side_m"]) < 1.0:
        v.append("A-7")

    if app["use"] == "apartment" and app["dwelling_units"] > 10:
        if app["parking_spaces"] < app["dwelling_units"] // 3:
            v.append("A-8")

    return {"approved": not v, "violations": v}

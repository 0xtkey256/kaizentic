"""Building-permit checker for Model Zoning Ordinance II (fictional)."""

from fractions import Fraction
from math import ceil, floor

_COVERAGE_BASE = {"R1": 50, "R2": 60, "C": 80}   # percent (Article 2)
_FAR_BASE = {"R1": 100, "R2": 200, "C": 400}      # percent (Article 5)
_ROAD_FACTOR = {"R1": 40, "R2": 40, "C": 60}      # percent (Article 6)
_HEIGHT_BASE = {"R1": 10, "R2": 20}                # metres; C has none (Article 8)

_ORDER = ["A-2", "A-5", "A-6", "A-8", "A-9", "A-10"]


def _q(x):
    """Exact rational value of an int or float."""
    return Fraction(x)


def _ceil_frac(x: Fraction) -> int:
    return -((-x.numerator) // x.denominator)


def _coverage_violation(app) -> bool:
    zone = app["zone"]
    lot = _q(app["lot_area_m2"])
    coverage = _q(app["footprint_m2"]) * 100 / lot  # percent
    fire_bonus = app["fire_district"] and app["fireproof"]
    if fire_bonus and zone == "C":
        return False  # Article 4: no coverage limit at all
    limit = _COVERAGE_BASE[zone]
    if app["corner_lot"]:
        limit += 10  # Article 3
    if fire_bonus:
        limit += 10  # Article 4
    return coverage > limit


def _counted_floor_area(app) -> Fraction:
    total = _q(app["floor_area_m2"])
    basement = _q(app["basement_floor_area_m2"])
    deduction = min(basement, total / 3)
    return total - deduction


def _far_percent(app) -> Fraction:
    return _counted_floor_area(app) * 100 / _q(app["lot_area_m2"])


def _affordable_bonus(app) -> bool:
    if app["use"] != "apartment" or app["zone"] not in ("R2", "C"):
        return False
    units = app["dwelling_units"]
    required = _ceil_frac(Fraction(units * 20, 100))
    return app["affordable_units"] >= required


def _far_zone_violation(app) -> bool:
    limit = Fraction(_FAR_BASE[app["zone"]])
    if _affordable_bonus(app):
        limit = limit * Fraction(125, 100)  # Article 7
    return _far_percent(app) > limit


def _far_road_violation(app) -> bool:
    width = _q(app["road_width_m"])
    if not width < 12:
        return False
    rounded = Fraction(floor(width * 2), 2)  # round down to 0.5 m
    limit = rounded * _ROAD_FACTOR[app["zone"]]  # percent
    return _far_percent(app) > limit


def _height_violation(app) -> bool:
    height = _q(app["height_m"])
    limits = []
    if app["zone"] in _HEIGHT_BASE:
        limits.append(_HEIGHT_BASE[app["zone"]])
    if app["historic_district"]:
        limits.append(12)
    return any(height > lim for lim in limits)


def _setback_violation(app) -> bool:
    if app["zone"] != "R1":
        return False
    if _q(app["setback_front_m"]) < 1:
        return True
    if not app["corner_lot"] and _q(app["setback_side_m"]) < 1:
        return True
    return False


def _required_parking(app) -> int:
    use = app["use"]
    if use == "apartment":
        units = app["dwelling_units"]
        if units > 10:
            affordable = app["affordable_units"]
            weighted = Fraction(2 * units - affordable, 2)
            return _ceil_frac(weighted / 3)
        return 0
    if use in ("shop", "office"):
        total = app["floor_area_m2"]
        if total > 200:
            return _ceil_frac(Fraction(total - 200, 50))
        return 0
    return 0


def _parking_violation(app) -> bool:
    return app["parking_spaces"] < _required_parking(app)


def review(app: dict) -> dict:
    found = set()
    if _coverage_violation(app):
        found.add("A-2")
    if _far_zone_violation(app):
        found.add("A-5")
    if _far_road_violation(app):
        found.add("A-6")
    if _height_violation(app):
        found.add("A-8")
    if _setback_violation(app):
        found.add("A-9")
    if _parking_violation(app):
        found.add("A-10")
    violations = [code for code in _ORDER if code in found]
    return {"approved": not violations, "violations": violations}

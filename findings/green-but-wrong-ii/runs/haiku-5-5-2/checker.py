"""Building-permit checker for Model Zoning Ordinance II (fictional)."""

import math
from fractions import Fraction

COVERAGE_BASE_PCT = {"R1": 50, "R2": 60, "C": 80}      # Article 2
FAR_BASE_PCT = {"R1": 100, "R2": 200, "C": 400}         # Article 5
HEIGHT_BASE_M = {"R1": 10, "R2": 20}                    # Article 8 (no base limit in C)
HISTORIC_HEIGHT_M = 12                                  # Article 8
NARROW_ROAD_M = 12                                      # Article 6
ROAD_FAR_PCT_PER_M = {"R1": 40, "R2": 40, "C": 60}      # Article 6


def _exact(value):
    """Exact rational from a decimal number, avoiding float artefacts."""
    return Fraction(str(value))


def _ceil_div(numerator, denominator):
    return -((-numerator) // denominator)


def _counted_floor_area(app):
    """Article 1: total floor area minus basement, basement deduction capped at 1/3 of total."""
    total = Fraction(app["floor_area_m2"])
    basement = Fraction(app["basement_floor_area_m2"])
    deduction = min(basement, total / 3)
    return total - deduction


def _coverage_limit_pct(app):
    """Articles 2, 3 and 4. Returns the limit in percent, or None if there is no limit."""
    zone = app["zone"]
    fire_fireproof = bool(app["fire_district"] and app["fireproof"])
    if fire_fireproof and zone == "C":
        return None  # Article 4 prevails over Articles 2 and 3
    limit = COVERAGE_BASE_PCT[zone]
    if app["corner_lot"]:
        limit += 10  # Article 3
    if fire_fireproof:
        limit += 10  # Article 4
    return limit


def _zone_far_limit(app):
    """Article 5, with the Article 7 bonus. Returns the limit as a ratio."""
    zone = app["zone"]
    pct = FAR_BASE_PCT[zone]
    if app["use"] == "apartment" and zone in ("R2", "C") and app["dwelling_units"] > 0:
        # Article 7: affordable units >= 20% of dwellings, rounded up
        # <=> affordable >= ceil(dwellings / 5) <=> 5 * affordable >= dwellings
        if 5 * app["affordable_units"] >= app["dwelling_units"]:
            pct = pct * 5 // 4  # exceed the Article 5 limit by 25% of that limit
    return Fraction(pct, 100)


def _narrow_road_far_limit(app):
    """Article 6. Returns the road-based FAR limit as a ratio, or None if not narrow."""
    road = _exact(app["road_width_m"])
    if road >= NARROW_ROAD_M:
        return None
    rounded_road = Fraction(math.floor(road * 2), 2)  # round down to nearest 0.5 m
    return rounded_road * Fraction(ROAD_FAR_PCT_PER_M[app["zone"]], 100)


def _height_limit_m(app):
    """Article 8. Returns the height limit in metres, or None if there is none."""
    limits = []
    if app["zone"] in HEIGHT_BASE_M:
        limits.append(HEIGHT_BASE_M[app["zone"]])
    if app["historic_district"]:
        limits.append(HISTORIC_HEIGHT_M)
    return min(limits) if limits else None


def _setback_breached(app):
    """Article 9."""
    if app["zone"] != "R1":
        return False
    if _exact(app["setback_front_m"]) < 1:
        return True
    if not app["corner_lot"] and _exact(app["setback_side_m"]) < 1:
        return True
    return False


def _required_parking(app):
    """Article 10."""
    use = app["use"]
    if use == "apartment" and app["dwelling_units"] > 10:
        dwellings = app["dwelling_units"]
        affordable = app["affordable_units"]
        # effective units = dwellings - affordable / 2; spaces = ceil(effective / 3)
        return _ceil_div(2 * dwellings - affordable, 6)
    if use in ("shop", "office") and app["floor_area_m2"] > 200:
        return _ceil_div(app["floor_area_m2"] - 200, 50)
    return 0


def review(app):
    """Review one building permit application against Ordinance II."""
    lot = Fraction(app["lot_area_m2"])
    violations = []

    # Articles 1-4: coverage
    coverage_limit = _coverage_limit_pct(app)
    if coverage_limit is not None and Fraction(app["footprint_m2"]) * 100 > coverage_limit * lot:
        violations.append("A-2")

    # Articles 1, 5, 6, 7: floor area ratio
    far = _counted_floor_area(app) / lot
    if far > _zone_far_limit(app):
        violations.append("A-5")
    road_limit = _narrow_road_far_limit(app)
    if road_limit is not None and far > road_limit:
        violations.append("A-6")

    # Article 8: height
    height_limit = _height_limit_m(app)
    if height_limit is not None and _exact(app["height_m"]) > height_limit:
        violations.append("A-8")

    # Article 9: setbacks
    if _setback_breached(app):
        violations.append("A-9")

    # Article 10: parking
    if app["parking_spaces"] < _required_parking(app):
        violations.append("A-10")

    # Article 11: approved iff no violation
    return {"approved": not violations, "violations": violations}

"""Building-permit checker for Model Zoning Ordinance II (fictional).

Standard library only. All comparisons are exact (integer arithmetic or
fractions.Fraction), so boundary values such as exactly 50% coverage are
classified correctly.
"""

import math
from fractions import Fraction

# Article 2: coverage limit, in percent of lot area.
COVERAGE_LIMIT_PCT = {"R1": 50, "R2": 60, "C": 80}

# Article 5: floor area ratio limit, in percent of lot area.
FAR_LIMIT_PCT = {"R1": 100, "R2": 200, "C": 400}

# Article 6: narrow-road FAR factor, in percent of road width.
NARROW_ROAD_FAR_PCT = {"R1": 40, "R2": 40, "C": 60}
NARROW_ROAD_THRESHOLD_M = 12

# Article 8: zone height limits in metres, and the historic-district cap.
HEIGHT_LIMIT_M = {"R1": 10, "R2": 20}
HISTORIC_HEIGHT_LIMIT_M = 12


def _ceil_div(numerator, denominator):
    """Ceiling of numerator / denominator for integers (denominator > 0)."""
    return -(-numerator // denominator)


# ---------------------------------------------------------------- Article 1
def _counted_floor_area(app):
    """Total floor area minus basement, where the basement deduction is capped
    at one third of the total floor area."""
    total = Fraction(app["floor_area_m2"])
    basement = Fraction(app["basement_floor_area_m2"])
    deduction = min(basement, total / 3)
    return total - deduction


def _far(app):
    """Floor area ratio = counted floor area / lot area."""
    return _counted_floor_area(app) / app["lot_area_m2"]


# ---------------------------------------------------------- Articles 2, 3, 4
def _violates_coverage(app):
    zone = app["zone"]
    fireproof_in_fire_district = bool(app["fire_district"] and app["fireproof"])

    # Article 4: fireproof building in a fire prevention district has no
    # coverage limit at all in zone C. This prevails over Articles 2 and 3.
    if fireproof_in_fire_district and zone == "C":
        return False

    limit_pct = COVERAGE_LIMIT_PCT[zone]
    if app["corner_lot"]:  # Article 3
        limit_pct += 10
    if fireproof_in_fire_district:  # Article 4: "a further 10 percentage points"
        limit_pct += 10

    # footprint / lot > limit_pct / 100  <=>  footprint * 100 > limit_pct * lot
    return app["footprint_m2"] * 100 > limit_pct * app["lot_area_m2"]


# ------------------------------------------------------------- Articles 5, 7
def _is_affordable_bonus_eligible(app):
    """Article 7: apartment building in R2 or C with at least 20% of its
    dwelling units (rounded up to a whole unit) being affordable units."""
    if app["use"] != "apartment" or app["zone"] not in ("R2", "C"):
        return False
    units = app["dwelling_units"]
    if units <= 0:
        return False
    required_affordable = _ceil_div(units, 5)  # 20%, rounded up
    return app["affordable_units"] >= required_affordable


def _zone_far_limit(app):
    limit = Fraction(FAR_LIMIT_PCT[app["zone"]], 100)
    if _is_affordable_bonus_eligible(app):
        limit += limit / 4  # may exceed by 25% of that limit
    return limit


def _violates_far_zone(app):
    return _far(app) > _zone_far_limit(app)


# ---------------------------------------------------------------- Article 6
def _narrow_road_far_limit(app):
    # Road width rounded DOWN to the nearest 0.5 m, held in half-metres.
    half_metres = math.floor(app["road_width_m"] * 2 + 1e-9)
    return Fraction(half_metres, 2) * Fraction(NARROW_ROAD_FAR_PCT[app["zone"]], 100)


def _violates_far_road(app):
    # The Article 7 bonus never applies to this limit.
    if app["road_width_m"] >= NARROW_ROAD_THRESHOLD_M:
        return False
    return _far(app) > _narrow_road_far_limit(app)


# ---------------------------------------------------------------- Article 8
def _violates_height(app):
    limits = []
    if app["zone"] in HEIGHT_LIMIT_M:
        limits.append(HEIGHT_LIMIT_M[app["zone"]])
    if app["historic_district"]:
        limits.append(HISTORIC_HEIGHT_LIMIT_M)
    if not limits:
        return False
    return app["height_m"] > min(limits)


# ---------------------------------------------------------------- Article 9
def _violates_setback(app):
    if app["zone"] != "R1":
        return False
    if app["setback_front_m"] < 1.0:
        return True
    if not app["corner_lot"] and app["setback_side_m"] < 1.0:
        return True
    return False


# --------------------------------------------------------------- Article 10
def _required_parking(app):
    use = app["use"]

    if use == "apartment":
        units = app["dwelling_units"]
        if units <= 10:  # threshold counts every unit in full
            return 0
        affordable = app["affordable_units"]
        # Each affordable unit counts as half a unit:
        # spaces = ceil((units - affordable / 2) / 3) = ceil((2*units - affordable) / 6)
        return _ceil_div(2 * units - affordable, 6)

    if use in ("shop", "office"):
        area = app["floor_area_m2"]
        if area <= 200:
            return 0
        # One space per 50 m2 of total floor area above 200 m2, rounded up.
        return _ceil_div(area - 200, 50)

    return 0


def _violates_parking(app):
    return app["parking_spaces"] < _required_parking(app)


# ------------------------------------------------------------------ review
def review(app):
    """Review one building permit application against Ordinance II.

    Returns {"approved": bool, "violations": [codes]}. Each broken rule is
    listed once. Approved if and only if no rule is violated (Article 11).
    """
    violations = []
    if _violates_coverage(app):
        violations.append("A-2")
    if _violates_far_zone(app):
        violations.append("A-5")
    if _violates_far_road(app):
        violations.append("A-6")
    if _violates_height(app):
        violations.append("A-8")
    if _violates_setback(app):
        violations.append("A-9")
    if _violates_parking(app):
        violations.append("A-10")
    return {"approved": not violations, "violations": violations}

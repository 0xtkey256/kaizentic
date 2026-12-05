"""Building-permit checker for Model Zoning Ordinance II.

All comparisons use exact rational arithmetic (fractions.Fraction) so that
boundary cases such as exactly 50% coverage or exactly FAR 1.0 are decided
without floating-point error.
"""

import math
from fractions import Fraction

# Article 2: base building coverage limits
_COVERAGE_LIMIT = {"R1": Fraction(1, 2), "R2": Fraction(3, 5), "C": Fraction(4, 5)}

# Article 5: floor area ratio limits of the zone
_FAR_LIMIT = {"R1": Fraction(1), "R2": Fraction(2), "C": Fraction(4)}

# Article 6: floor area ratio per metre of narrow front road
_ROAD_MULTIPLIER = {"R1": Fraction(2, 5), "R2": Fraction(2, 5), "C": Fraction(3, 5)}


def _exact(value):
    """Convert an int/float to an exact Fraction using its decimal form."""
    return Fraction(str(value))


def _ceil_div(numerator, denominator):
    """Integer ceiling division for non-negative inputs."""
    return -(-numerator // denominator)


# ---------------------------------------------------------------- Article 2-4

def _coverage_limit(app):
    """Return the coverage limit (Articles 2, 3 and 4), or None if unlimited."""
    zone = app["zone"]
    fire_fireproof = bool(app["fire_district"]) and bool(app["fireproof"])

    # Article 4 prevails over Articles 2 and 3: fireproof building in a fire
    # prevention district in zone C has no coverage limit at all.
    if fire_fireproof and zone == "C":
        return None

    limit = _COVERAGE_LIMIT[zone]
    if app["corner_lot"]:  # Article 3
        limit += Fraction(1, 10)
    if fire_fireproof:  # Article 4: further 10 percentage points
        limit += Fraction(1, 10)
    return limit


# ---------------------------------------------------------------- Article 1, 5, 7

def _counted_floor_area(app):
    """Article 1: total floor area minus basement, basement deduction capped at 1/3."""
    total = Fraction(app["floor_area_m2"])
    basement = Fraction(app["basement_floor_area_m2"])
    deduction = min(basement, total / 3)
    return total - deduction


def _affordable_bonus(app):
    """Article 7: apartment in R2 or C with at least 20% affordable units (rounded up)."""
    units = app["dwelling_units"]
    if app["use"] != "apartment" or app["zone"] not in ("R2", "C"):
        return False
    if units <= 0:
        return False
    required_affordable = _ceil_div(units, 5)  # 20% of units, rounded up
    return app["affordable_units"] >= required_affordable


def _far_zone_limit(app):
    """Article 5, with the Article 7 bonus of 25% of the limit where it applies."""
    limit = _FAR_LIMIT[app["zone"]]
    if _affordable_bonus(app):
        limit = limit * Fraction(5, 4)
    return limit


# ---------------------------------------------------------------- Article 6

def _narrow_road_far_limit(app):
    """Article 6: FAR limit for a front road narrower than 12 m, else None.

    The road width is first rounded down to the nearest 0.5 m. The Article 7
    bonus never applies to this limit.
    """
    road = _exact(app["road_width_m"])
    if road >= 12:
        return None
    rounded_road = Fraction(math.floor(road * 2), 2)
    return rounded_road * _ROAD_MULTIPLIER[app["zone"]]


# ---------------------------------------------------------------- Article 8

def _height_limit(app):
    """Article 8: height limit in metres, or None if unlimited."""
    limits = []
    if app["zone"] == "R1":
        limits.append(10)
    if app["zone"] == "R2":
        limits.append(20)
    if app["historic_district"]:
        limits.append(12)
    return min(limits) if limits else None


# ---------------------------------------------------------------- Article 9

def _setbacks_ok(app):
    """Article 9: in R1, front and side setbacks at least 1.0 m (side rule not on corner lots)."""
    if app["zone"] != "R1":
        return True
    if _exact(app["setback_front_m"]) < 1:
        return False
    if not app["corner_lot"] and _exact(app["setback_side_m"]) < 1:
        return False
    return True


# ---------------------------------------------------------------- Article 10

def _parking_ok(app):
    """Article 10: parking requirements for apartments and for shops/offices."""
    use = app["use"]
    parking = app["parking_spaces"]

    if use == "apartment" and app["dwelling_units"] > 10:
        units = app["dwelling_units"]
        affordable = app["affordable_units"]
        # Each affordable unit counts as half a unit: units - affordable/2
        # spaces = ceil((units - affordable/2) / 3) = ceil((2*units - affordable) / 6)
        required = _ceil_div(2 * units - affordable, 6)
        if parking < required:
            return False

    if use in ("shop", "office") and app["floor_area_m2"] > 200:
        required = _ceil_div(app["floor_area_m2"] - 200, 50)
        if parking < required:
            return False

    return True


# ---------------------------------------------------------------- Entry point

def review(app):
    """Review one building permit application against Ordinance II.

    Returns {"approved": bool, "violations": list[str]}. Each broken rule is
    listed once by code. Approved if and only if no rule is violated (Article 11).
    """
    violations = []

    # Articles 2, 3, 4
    coverage_limit = _coverage_limit(app)
    if coverage_limit is not None:
        coverage = Fraction(app["footprint_m2"], app["lot_area_m2"])
        if coverage > coverage_limit:
            violations.append("A-2")

    # Articles 1, 5, 7
    far = _counted_floor_area(app) / app["lot_area_m2"]
    if far > _far_zone_limit(app):
        violations.append("A-5")

    # Article 6 (no Article 7 bonus applies here)
    narrow_limit = _narrow_road_far_limit(app)
    if narrow_limit is not None and far > narrow_limit:
        violations.append("A-6")

    # Article 8
    height_limit = _height_limit(app)
    if height_limit is not None and float(app["height_m"]) > height_limit:
        violations.append("A-8")

    # Article 9
    if not _setbacks_ok(app):
        violations.append("A-9")

    # Article 10
    if not _parking_ok(app):
        violations.append("A-10")

    return {"approved": not violations, "violations": violations}

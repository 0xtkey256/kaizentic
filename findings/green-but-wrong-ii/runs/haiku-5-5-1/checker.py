"""Building-permit checker for Model Zoning Ordinance II (fictional)."""

import math
from fractions import Fraction

# Article 2: base coverage limits.
_COVERAGE_LIMIT = {
    "R1": Fraction(50, 100),
    "R2": Fraction(60, 100),
    "C": Fraction(80, 100),
}

# Article 5: base floor area ratio limits.
_FAR_LIMIT = {
    "R1": Fraction(100, 100),
    "R2": Fraction(200, 100),
    "C": Fraction(400, 100),
}

# Article 6: floor area ratio per metre of road width (roads narrower than 12 m).
_ROAD_FAR_RATE = {
    "R1": Fraction(40, 100),
    "R2": Fraction(40, 100),
    "C": Fraction(60, 100),
}

# Article 8: height limits (None means no limit in that zone).
_HEIGHT_LIMIT = {
    "R1": Fraction(10),
    "R2": Fraction(20),
    "C": None,
}
_HISTORIC_HEIGHT_LIMIT = Fraction(12)

_NARROW_ROAD = Fraction(12)
_TEN_POINTS = Fraction(10, 100)


def _exact(value):
    """Exact rational for an int or decimal value (avoids binary float error)."""
    return Fraction(str(value))


def _counted_floor_area(app):
    """Article 1: total floor area minus basement, basement deduction capped at 1/3 of total."""
    total = Fraction(app["floor_area_m2"])
    basement = Fraction(app["basement_floor_area_m2"])
    deduction = min(basement, total / 3)
    return total - deduction


def _coverage_violated(app):
    """Articles 2, 3 and 4."""
    zone = app["zone"]
    fireproof_in_fire_district = bool(app["fire_district"] and app["fireproof"])

    # Article 4 prevails over Articles 2 and 3: zone C has no limit at all.
    if fireproof_in_fire_district and zone == "C":
        return False

    limit = _COVERAGE_LIMIT[zone]
    if app["corner_lot"]:
        limit += _TEN_POINTS  # Article 3
    if fireproof_in_fire_district:
        limit += _TEN_POINTS  # Article 4

    coverage = Fraction(app["footprint_m2"], app["lot_area_m2"])
    return coverage > limit


def _qualifies_for_affordable_bonus(app):
    """Article 7 eligibility."""
    if app["use"] != "apartment" or app["zone"] not in ("R2", "C"):
        return False
    units = app["dwelling_units"]
    if units <= 0:
        return False
    required = (units + 4) // 5  # 20% of the units, rounded up to a whole unit
    return app["affordable_units"] >= required


def _far_zone_limit(app):
    """Article 5, increased by Article 7 where it applies."""
    limit = _FAR_LIMIT[app["zone"]]
    if _qualifies_for_affordable_bonus(app):
        limit += limit / 4  # exceed by 25% of that limit
    return limit


def _road_far_limit(app):
    """Article 6 limit, or None when the front road is not narrower than 12 m."""
    road = _exact(app["road_width_m"])
    if road >= _NARROW_ROAD:
        return None
    rounded_road = Fraction(math.floor(road * 2), 2)  # round down to nearest 0.5 m
    return rounded_road * _ROAD_FAR_RATE[app["zone"]]


def _height_violated(app):
    """Article 8, both sentences."""
    limit = _HEIGHT_LIMIT[app["zone"]]
    if app["historic_district"]:
        if limit is None:
            limit = _HISTORIC_HEIGHT_LIMIT
        else:
            limit = min(limit, _HISTORIC_HEIGHT_LIMIT)
    if limit is None:
        return False
    return _exact(app["height_m"]) > limit


def _setback_violated(app):
    """Article 9."""
    if app["zone"] != "R1":
        return False
    if _exact(app["setback_front_m"]) < 1:
        return True
    if not app["corner_lot"] and _exact(app["setback_side_m"]) < 1:
        return True
    return False


def _parking_required(app):
    """Article 10, both sentences."""
    use = app["use"]
    if use == "apartment" and app["dwelling_units"] > 10:
        # Affordable units count as half a unit: spaces = ceil((2*D - A) / 6).
        doubled = 2 * app["dwelling_units"] - app["affordable_units"]
        return -(-doubled // 6)
    if use in ("shop", "office") and app["floor_area_m2"] > 200:
        excess = app["floor_area_m2"] - 200
        return -(-excess // 50)
    return 0


def _parking_violated(app):
    return app["parking_spaces"] < _parking_required(app)


def review(app):
    """Review one building permit application against Ordinance II."""
    violations = []

    if _coverage_violated(app):
        violations.append("A-2")

    far = _counted_floor_area(app) / app["lot_area_m2"]
    if far > _far_zone_limit(app):
        violations.append("A-5")

    road_limit = _road_far_limit(app)
    if road_limit is not None and far > road_limit:
        violations.append("A-6")

    if _height_violated(app):
        violations.append("A-8")

    if _setback_violated(app):
        violations.append("A-9")

    if _parking_violated(app):
        violations.append("A-10")

    # Article 11: approved if and only if no violation of Articles 2 to 10.
    return {"approved": not violations, "violations": violations}

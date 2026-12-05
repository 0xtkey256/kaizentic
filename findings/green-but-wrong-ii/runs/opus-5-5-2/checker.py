"""Building-permit checker for Model Zoning Ordinance II (fictional).

All arithmetic is exact (fractions.Fraction) so boundary cases such as
"exactly 50 %" are never disturbed by floating-point rounding.
"""
from fractions import Fraction
import math

_COVERAGE_PCT = {"R1": 50, "R2": 60, "C": 80}          # Article 2
_FAR_PCT = {"R1": 100, "R2": 200, "C": 400}            # Article 5
_ROAD_FACTOR_PCT = {"R1": 40, "R2": 40, "C": 60}       # Article 6
_HEIGHT_M = {"R1": 10, "R2": 20}                       # Article 8 (C: none)
_HISTORIC_HEIGHT_M = 12

_CODE_ORDER = ["A-2", "A-5", "A-6", "A-8", "A-9", "A-10"]


def _q(x):
    """Exact rational from int/float/str (floats via their shortest repr)."""
    if isinstance(x, Fraction):
        return x
    if isinstance(x, int) and not isinstance(x, bool):
        return Fraction(x)
    return Fraction(str(x))


def _ceil(fr):
    fr = _q(fr)
    return -((-fr.numerator) // fr.denominator)


def counted_floor_area(app):
    """Article 1: total minus basement, deduction capped at 1/3 of total."""
    total = _q(app["floor_area_m2"])
    basement = _q(app["basement_floor_area_m2"])
    deduction = min(basement, total / 3)
    return total - deduction


def floor_area_ratio_pct(app):
    return counted_floor_area(app) / _q(app["lot_area_m2"]) * 100


def coverage_limit_pct(app):
    """Articles 2, 3, 4. Returns None when there is no limit."""
    zone = app["zone"]
    fire_fireproof = bool(app["fire_district"]) and bool(app["fireproof"])
    if fire_fireproof and zone == "C":
        return None                                    # Article 4, zone C
    limit = Fraction(_COVERAGE_PCT[zone])
    if app["corner_lot"]:
        limit += 10                                    # Article 3
    if fire_fireproof:
        limit += 10                                    # Article 4 ("further")
    return limit


def affordable_bonus_applies(app):
    """Article 7."""
    if app["use"] != "apartment" or app["zone"] not in ("R2", "C"):
        return False
    units = int(app["dwelling_units"])
    if units <= 0:
        return False
    required = _ceil(Fraction(units * 20, 100))        # rounded up to a whole unit
    return int(app["affordable_units"]) >= required


def zone_far_limit_pct(app):
    """Articles 5 and 7."""
    base = Fraction(_FAR_PCT[app["zone"]])
    if affordable_bonus_applies(app):
        base += base * Fraction(25, 100)
    return base


def road_far_limit_pct(app):
    """Article 6. Returns None when the front road is 12 m or wider."""
    width = _q(app["road_width_m"])
    if width >= 12:
        return None
    rounded = Fraction(math.floor(width * 2), 2)       # down to nearest 0.5 m
    return rounded * _ROAD_FACTOR_PCT[app["zone"]]


def height_limit_m(app):
    """Article 8. Returns None when there is no limit."""
    limits = []
    if app["zone"] in _HEIGHT_M:
        limits.append(Fraction(_HEIGHT_M[app["zone"]]))
    if app["historic_district"]:
        limits.append(Fraction(_HISTORIC_HEIGHT_M))
    return min(limits) if limits else None


def required_parking(app):
    """Article 10."""
    use = app["use"]
    if use == "apartment":
        units = int(app["dwelling_units"])
        if units > 10:                                 # threshold counts every unit in full
            aff = int(app["affordable_units"])
            effective = Fraction(units - aff) + Fraction(aff, 2)
            return _ceil(effective / 3)
        return 0
    if use in ("shop", "office"):
        total = _q(app["floor_area_m2"])
        if total > 200:
            return _ceil((total - 200) / 50)
        return 0
    return 0


def review(app):
    violations = set()

    # Articles 2-4: coverage
    cov_limit = coverage_limit_pct(app)
    if cov_limit is not None:
        coverage = _q(app["footprint_m2"]) / _q(app["lot_area_m2"]) * 100
        if coverage > cov_limit:
            violations.add("A-2")

    # Articles 5-7: floor area ratio
    far = floor_area_ratio_pct(app)
    if far > zone_far_limit_pct(app):
        violations.add("A-5")
    road_limit = road_far_limit_pct(app)
    if road_limit is not None and far > road_limit:
        violations.add("A-6")

    # Article 8: height
    h_limit = height_limit_m(app)
    if h_limit is not None and _q(app["height_m"]) > h_limit:
        violations.add("A-8")

    # Article 9: setbacks
    if app["zone"] == "R1":
        if _q(app["setback_front_m"]) < 1:
            violations.add("A-9")
        if not app["corner_lot"] and _q(app["setback_side_m"]) < 1:
            violations.add("A-9")

    # Article 10: parking
    if int(app["parking_spaces"]) < required_parking(app):
        violations.add("A-10")

    ordered = [c for c in _CODE_ORDER if c in violations]
    return {"approved": not ordered, "violations": ordered}

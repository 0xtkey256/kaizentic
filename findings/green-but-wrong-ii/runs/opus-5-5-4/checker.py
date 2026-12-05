"""Building-permit checker for Model Zoning Ordinance II (fictional)."""
from fractions import Fraction
import math

_COVERAGE_PCT = {"R1": 50, "R2": 60, "C": 80}
_FAR_PCT = {"R1": 100, "R2": 200, "C": 400}
_HEIGHT_M = {"R1": 10, "R2": 20}  # C has no zone height limit
_ROAD_FACTOR_PCT = {"R1": 40, "R2": 40, "C": 60}


def _num(x):
    """Exact rational value of an int/float as written (avoids binary float noise)."""
    if isinstance(x, int):
        return Fraction(x)
    return Fraction(str(x))


def _ceil(fr):
    fr = Fraction(fr)
    return -((-fr.numerator) // fr.denominator)


def _coverage_limit_pct(app):
    """Return the coverage limit in percent, or None for no limit (Articles 2-4)."""
    zone = app["zone"]
    limit = _COVERAGE_PCT[zone]
    if app["corner_lot"]:
        limit += 10
    if app["fire_district"] and app["fireproof"]:
        if zone == "C":
            return None
        limit += 10
    return limit


def _counted_floor_area(app):
    total = Fraction(app["floor_area_m2"])
    deduction = min(Fraction(app["basement_floor_area_m2"]), total / 3)
    return total - deduction


def _bonus_applies(app):
    """Article 7: affordable-housing bonus to the Article 5 limit."""
    if app["use"] != "apartment" or app["zone"] not in ("R2", "C"):
        return False
    units = app["dwelling_units"]
    if units <= 0:
        return False
    required = _ceil(Fraction(units, 5))  # 20 %, rounded up to a whole unit
    return app["affordable_units"] >= required


def _far_zone_limit_pct(app):
    limit = Fraction(_FAR_PCT[app["zone"]])
    if _bonus_applies(app):
        limit = limit * Fraction(5, 4)
    return limit


def _far_road_limit_pct(app):
    """Article 6 limit in percent, or None if the road is at least 12 m wide."""
    width = _num(app["road_width_m"])
    if width >= 12:
        return None
    rounded = Fraction(math.floor(width * 2), 2)
    return rounded * _ROAD_FACTOR_PCT[app["zone"]]


def _height_limit(app):
    limits = []
    if app["zone"] in _HEIGHT_M:
        limits.append(Fraction(_HEIGHT_M[app["zone"]]))
    if app["historic_district"]:
        limits.append(Fraction(12))
    return min(limits) if limits else None


def _required_parking(app):
    required = 0
    use = app["use"]
    if use == "apartment" and app["dwelling_units"] > 10:
        units = app["dwelling_units"]
        affordable = app["affordable_units"]
        weighted = Fraction(units - affordable) + Fraction(affordable, 2)
        required = _ceil(weighted / 3)
    elif use in ("shop", "office") and app["floor_area_m2"] > 200:
        required = _ceil(Fraction(app["floor_area_m2"] - 200, 50))
    return required


def review(app):
    violations = []
    lot = Fraction(app["lot_area_m2"])

    # Articles 2, 3, 4: coverage
    cov_limit = _coverage_limit_pct(app)
    if cov_limit is not None:
        if Fraction(app["footprint_m2"]) * 100 > cov_limit * lot:
            violations.append("A-2")

    # Articles 5, 7: zone FAR limit
    counted = _counted_floor_area(app)
    far_pct = counted * 100 / lot
    if far_pct > _far_zone_limit_pct(app):
        violations.append("A-5")

    # Article 6: narrow front road
    road_limit = _far_road_limit_pct(app)
    if road_limit is not None and far_pct > road_limit:
        violations.append("A-6")

    # Article 8: height
    h_limit = _height_limit(app)
    if h_limit is not None and _num(app["height_m"]) > h_limit:
        violations.append("A-8")

    # Article 9: setbacks
    if app["zone"] == "R1":
        bad = _num(app["setback_front_m"]) < 1
        if not app["corner_lot"] and _num(app["setback_side_m"]) < 1:
            bad = True
        if bad:
            violations.append("A-9")

    # Article 10: parking
    if app["parking_spaces"] < _required_parking(app):
        violations.append("A-10")

    return {"approved": not violations, "violations": violations}

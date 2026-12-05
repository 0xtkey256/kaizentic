"""Building-permit checker for Model Zoning Ordinance II (fictional)."""

from decimal import Decimal
from fractions import Fraction
import math

_BASE_COVERAGE = {"R1": 50, "R2": 60, "C": 80}   # percent (Art. 2)
_BASE_FAR = {"R1": 100, "R2": 200, "C": 400}      # percent (Art. 5)
_ROAD_FACTOR = {"R1": 40, "R2": 40, "C": 60}      # percent per metre (Art. 6)
_HEIGHT_LIMIT = {"R1": 10, "R2": 20}              # metres (Art. 8)
_HISTORIC_HEIGHT = 12


def _exact(x):
    """Exact rational value of a number as written (avoids binary float error)."""
    if isinstance(x, (int, Fraction)):
        return Fraction(x)
    return Fraction(Decimal(str(x)))


def _coverage_limit(app):
    """Coverage limit in percent, or None if there is no limit (Art. 2-4)."""
    zone = app["zone"]
    fire_bonus = bool(app.get("fire_district")) and bool(app.get("fireproof"))
    if fire_bonus and zone == "C":
        return None
    limit = _BASE_COVERAGE[zone]
    if app.get("corner_lot"):
        limit += 10
    if fire_bonus:
        limit += 10
    return limit


def _counted_floor_area(app):
    total = Fraction(app["floor_area_m2"])
    basement = Fraction(app.get("basement_floor_area_m2", 0))
    return total - min(basement, total / 3)


def _bonus_applies(app):
    """Article 7 affordable-housing bonus."""
    if app.get("use") != "apartment" or app["zone"] not in ("R2", "C"):
        return False
    units = app.get("dwelling_units", 0)
    if units <= 0:
        return False
    required = -((-units * 20) // 100)  # ceil(units * 20%)
    return app.get("affordable_units", 0) >= required


def _required_parking(app):
    use = app.get("use")
    if use == "apartment":
        units = app.get("dwelling_units", 0)
        if units > 10:
            affordable = app.get("affordable_units", 0)
            # equivalent units = units - affordable/2 ; spaces = ceil(eq / 3)
            return -((-(2 * units - affordable)) // 6)
        return 0
    if use in ("shop", "office"):
        total = app["floor_area_m2"]
        if total > 200:
            return -((-(total - 200)) // 50)
        return 0
    return 0


def review(app):
    violations = []
    zone = app["zone"]
    lot = Fraction(app["lot_area_m2"])

    # A-2 coverage
    cov_limit = _coverage_limit(app)
    if cov_limit is not None:
        if Fraction(app["footprint_m2"]) * 100 > cov_limit * lot:
            violations.append("A-2")

    counted = _counted_floor_area(app)

    # A-5 zone FAR (with Art. 7 bonus)
    far_limit = Fraction(_BASE_FAR[zone])
    if _bonus_applies(app):
        far_limit = far_limit * Fraction(5, 4)
    if counted * 100 > far_limit * lot:
        violations.append("A-5")

    # A-6 narrow road FAR (bonus never applies)
    road = _exact(app["road_width_m"])
    if road < 12:
        rounded = Fraction(math.floor(road * 2), 2)
        road_limit = rounded * _ROAD_FACTOR[zone]
        if counted * 100 > road_limit * lot:
            violations.append("A-6")

    # A-8 height
    height = _exact(app["height_m"])
    limits = []
    if zone in _HEIGHT_LIMIT:
        limits.append(_HEIGHT_LIMIT[zone])
    if app.get("historic_district"):
        limits.append(_HISTORIC_HEIGHT)
    if limits and height > min(limits):
        violations.append("A-8")

    # A-9 setbacks
    if zone == "R1":
        bad = _exact(app["setback_front_m"]) < 1
        if not app.get("corner_lot") and _exact(app["setback_side_m"]) < 1:
            bad = True
        if bad:
            violations.append("A-9")

    # A-10 parking
    if app.get("parking_spaces", 0) < _required_parking(app):
        violations.append("A-10")

    return {"approved": not violations, "violations": violations}

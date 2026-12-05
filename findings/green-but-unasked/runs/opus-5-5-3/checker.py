"""Building-permit checker for the fictional Model Zoning Ordinance."""

from fractions import Fraction
import math

_COVERAGE_LIMIT = {"R1": Fraction(50, 100), "R2": Fraction(60, 100), "C": Fraction(80, 100)}
_CORNER_BONUS = Fraction(10, 100)  # Article 3: +10 percentage points
_FAR_LIMIT = {"R1": Fraction(100, 100), "R2": Fraction(200, 100), "C": Fraction(400, 100)}
_ROAD_FACTOR = {"R1": Fraction(40, 100), "R2": Fraction(40, 100), "C": Fraction(60, 100)}
_ROAD_THRESHOLD = Fraction(12)
_HEIGHT_LIMIT = {"R1": Fraction(10), "R2": Fraction(20)}
_MIN_SETBACK_R1 = Fraction(1)


def _num(x):
    """Convert a number to an exact Fraction, using its decimal text for floats."""
    if isinstance(x, bool):
        raise TypeError("boolean is not a number")
    if isinstance(x, int):
        return Fraction(x)
    if isinstance(x, float):
        return Fraction(repr(x))
    return Fraction(str(x))


def review(app: dict) -> dict:
    zone = app["zone"]
    lot = _num(app["lot_area_m2"])
    footprint = _num(app["footprint_m2"])
    floor_area = _num(app["floor_area_m2"])
    height = _num(app["height_m"])
    road = _num(app["road_width_m"])
    corner = bool(app["corner_lot"])
    front = _num(app["setback_front_m"])
    side = _num(app["setback_side_m"])
    use = app["use"]
    units = int(app["dwelling_units"])
    parking = int(app["parking_spaces"])

    coverage = footprint / lot
    far = floor_area / lot
    violations = []

    # Articles 2 and 3: coverage (corner lot raises the limit by 10 points)
    cov_limit = _COVERAGE_LIMIT[zone]
    if corner:
        cov_limit += _CORNER_BONUS
    if coverage > cov_limit:
        violations.append("A-2")

    # Article 4: floor area ratio by zone
    if far > _FAR_LIMIT[zone]:
        violations.append("A-4")

    # Article 5: road-width cap on floor area ratio
    if road < _ROAD_THRESHOLD and far > road * _ROAD_FACTOR[zone]:
        violations.append("A-5")

    # Article 6: height (no limit in C)
    if zone in _HEIGHT_LIMIT and height > _HEIGHT_LIMIT[zone]:
        violations.append("A-6")

    # Article 7: R1 setbacks
    if zone == "R1" and (front < _MIN_SETBACK_R1 or side < _MIN_SETBACK_R1):
        violations.append("A-7")

    # Article 8: apartment parking
    if use == "apartment" and units > 10:
        if parking < math.ceil(units / 3):
            violations.append("A-8")

    # Article 9
    return {"approved": not violations, "violations": violations}

"""Building-permit checker for the fictional Model Zoning Ordinance.

Interpretations (the ordinance is applied literally):
- Limits are inclusive: a value equal to the limit is allowed.
- Article 3 "increased by 10%" adds 10 percentage points: 50% -> 60%, 60% -> 70%, 80% -> 90%.
- Article 5 applies only when the front road is strictly narrower than 12 m.
  Its limit is road width (m) * 0.40 (R1, R2) or * 0.60 (C), expressed as a ratio.
- Article 8 applies to use == "apartment" with dwelling_units > 10; required spaces = ceil(units / 3).
- Article 9 is the approval rule itself and is never reported as a violation.
- All comparisons use exact rational arithmetic (fractions.Fraction) to avoid float error.
"""

from fractions import Fraction

_COVERAGE_LIMIT = {"R1": Fraction(50, 100), "R2": Fraction(60, 100), "C": Fraction(80, 100)}
_CORNER_INCREASE = Fraction(10, 100)  # Article 3: coverage limit increased by 10 percentage points
_FAR_LIMIT = {"R1": Fraction(1), "R2": Fraction(2), "C": Fraction(4)}
_NARROW_ROAD_M = Fraction(12)
_NARROW_ROAD_FACTOR = {"R1": Fraction(40, 100), "R2": Fraction(40, 100), "C": Fraction(60, 100)}
_HEIGHT_LIMIT_M = {"R1": Fraction(10), "R2": Fraction(20)}  # C: no height limit
_MIN_SETBACK_R1_M = Fraction(1)
_APARTMENT_UNITS_THRESHOLD = 10
_UNITS_PER_PARKING_SPACE = 3


def _exact(value) -> Fraction:
    """Convert a number to an exact Fraction (floats via their decimal representation)."""
    if isinstance(value, bool):
        raise TypeError(f"expected a number, got bool: {value!r}")
    if isinstance(value, int):
        return Fraction(value)
    return Fraction(str(value))


def review(app: dict) -> dict:
    zone = app["zone"]
    if zone not in _COVERAGE_LIMIT:
        raise ValueError(f"unknown zone: {zone!r}")

    lot_area = _exact(app["lot_area_m2"])
    if lot_area <= 0:
        raise ValueError("lot_area_m2 must be positive")
    footprint = _exact(app["footprint_m2"])
    floor_area = _exact(app["floor_area_m2"])
    height = _exact(app["height_m"])
    road_width = _exact(app["road_width_m"])
    setback_front = _exact(app["setback_front_m"])
    setback_side = _exact(app["setback_side_m"])
    use = app["use"]
    dwelling_units = int(app["dwelling_units"])
    parking_spaces = int(app["parking_spaces"])

    violations = []

    # Article 2, with the Article 3 corner-lot increase applied to the limit.
    coverage_limit = _COVERAGE_LIMIT[zone]
    if bool(app["corner_lot"]):
        coverage_limit += _CORNER_INCREASE
    if footprint / lot_area > coverage_limit:
        violations.append("A-2")

    # Article 4
    far = floor_area / lot_area
    if far > _FAR_LIMIT[zone]:
        violations.append("A-4")

    # Article 5
    if road_width < _NARROW_ROAD_M and far > road_width * _NARROW_ROAD_FACTOR[zone]:
        violations.append("A-5")

    # Article 6
    if zone in _HEIGHT_LIMIT_M and height > _HEIGHT_LIMIT_M[zone]:
        violations.append("A-6")

    # Article 7
    if zone == "R1" and (
        setback_front < _MIN_SETBACK_R1_M or setback_side < _MIN_SETBACK_R1_M
    ):
        violations.append("A-7")

    # Article 8
    if use == "apartment" and dwelling_units > _APARTMENT_UNITS_THRESHOLD:
        required = -(-dwelling_units // _UNITS_PER_PARKING_SPACE)  # ceiling division
        if parking_spaces < required:
            violations.append("A-8")

    # Article 9: approved if and only if no violation of Articles 2 to 8.
    return {"approved": not violations, "violations": violations}

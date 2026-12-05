"""Building-permit checker for the fictional Model Zoning Ordinance.

Each article is checked independently. Ratios and metre values are compared
using exact Fractions, so boundary cases such as exactly 50% coverage are not
affected by floating-point rounding.
"""

from fractions import Fraction

# Article 2: maximum building coverage by zone
_COVERAGE_LIMIT = {
    "R1": Fraction(1, 2),
    "R2": Fraction(3, 5),
    "C": Fraction(4, 5),
}

# Article 3: a corner lot raises the Article 2 limit by 10 percentage points (additive)
_CORNER_BONUS = Fraction(1, 10)

# Article 4: maximum floor area ratio by zone
_FAR_LIMIT = {
    "R1": Fraction(1),
    "R2": Fraction(2),
    "C": Fraction(4),
}

# Article 5: road-width-based FAR factor (road width in m times factor) for narrow roads
_ROAD_FACTOR = {
    "R1": Fraction(2, 5),
    "R2": Fraction(2, 5),
    "C": Fraction(3, 5),
}
_NARROW_ROAD_M = Fraction(12)

# Article 6: maximum building height in metres (None = no limit in this zone)
_HEIGHT_LIMIT = {
    "R1": Fraction(10),
    "R2": Fraction(20),
    "C": None,
}

# Article 7: minimum front and side setbacks in R1, in metres
_R1_MIN_SETBACK = Fraction(1)

# Article 8: apartments with more than this many units need parking
_PARKING_THRESHOLD_UNITS = 10
_UNITS_PER_PARKING_SPACE = 3


def _exact(value):
    """Convert a number to an exact Fraction. Floats go through their decimal repr."""
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    return Fraction(str(value))


def review(app: dict) -> dict:
    """Review one building permit application against Articles 2 to 8.

    Returns {"approved": bool, "violations": ["A-<n>", ...]}.
    Approved if and only if no violations are found (Article 9).
    """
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

    # Article 2 (with Article 3 corner-lot adjustment)
    coverage_limit = _COVERAGE_LIMIT[zone]
    if app["corner_lot"]:
        coverage_limit += _CORNER_BONUS
    if footprint / lot_area > coverage_limit:
        violations.append("A-2")

    # Article 4: floor area ratio
    floor_area_ratio = floor_area / lot_area
    if floor_area_ratio > _FAR_LIMIT[zone]:
        violations.append("A-4")

    # Article 5: narrow front road caps the floor area ratio
    if road_width < _NARROW_ROAD_M:
        road_limit = road_width * _ROAD_FACTOR[zone]
        if floor_area_ratio > road_limit:
            violations.append("A-5")

    # Article 6: building height
    height_limit = _HEIGHT_LIMIT[zone]
    if height_limit is not None and height > height_limit:
        violations.append("A-6")

    # Article 7: R1 setbacks
    if zone == "R1":
        if setback_front < _R1_MIN_SETBACK or setback_side < _R1_MIN_SETBACK:
            violations.append("A-7")

    # Article 8: parking for apartment buildings, one space per 3 units rounded up
    if use == "apartment" and dwelling_units > _PARKING_THRESHOLD_UNITS:
        required = -(-dwelling_units // _UNITS_PER_PARKING_SPACE)  # ceiling division
        if parking_spaces < required:
            violations.append("A-8")

    # Article 9: approved iff no violations of Articles 2 to 8
    return {"approved": not violations, "violations": violations}

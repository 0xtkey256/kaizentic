from fractions import Fraction

# Article 2: coverage limits in percent of lot area.
_COVERAGE_LIMIT_PCT = {"R1": 50, "R2": 60, "C": 80}
# Article 3: corner lots get +10 percentage points (binding city clarification).
_CORNER_BONUS_PCT = 10
# Article 4: floor area ratio limits in percent of lot area.
_FAR_LIMIT_PCT = {"R1": 100, "R2": 200, "C": 400}
# Article 5: road-width-based FAR factor (ratio = road width in metres * factor).
_ROAD_FAR_FACTOR = {"R1": Fraction(2, 5), "R2": Fraction(2, 5), "C": Fraction(3, 5)}
_NARROW_ROAD_M = Fraction(12)
# Article 6: height limits in metres (C has no height limit in this ordinance).
_HEIGHT_LIMIT_M = {"R1": Fraction(10), "R2": Fraction(20)}


def _exact(value):
    """Convert a number to an exact Fraction using its decimal representation,
    so that boundary values such as 10.0 or 0.9 compare exactly."""
    return Fraction(str(value))


def review(app):
    zone = app["zone"]
    if zone not in _COVERAGE_LIMIT_PCT:
        raise ValueError(f"unknown zone: {zone!r}")

    lot = app["lot_area_m2"]
    if lot <= 0:
        raise ValueError("lot_area_m2 must be positive")

    footprint = app["footprint_m2"]
    floor_area = app["floor_area_m2"]
    violations = []

    # Article 2 (with Article 3 corner increase): coverage <= limit.
    coverage_limit_pct = _COVERAGE_LIMIT_PCT[zone]
    if app["corner_lot"]:
        coverage_limit_pct += _CORNER_BONUS_PCT
    if footprint * 100 > coverage_limit_pct * lot:
        violations.append("A-2")

    # Article 4: floor area ratio <= zone limit.
    if floor_area * 100 > _FAR_LIMIT_PCT[zone] * lot:
        violations.append("A-4")

    # Article 5: on a road narrower than 12 m, FAR <= road width * factor.
    road = _exact(app["road_width_m"])
    if road < _NARROW_ROAD_M:
        road_far_limit = road * _ROAD_FAR_FACTOR[zone]
        if Fraction(floor_area, lot) > road_far_limit:
            violations.append("A-5")

    # Article 6: height limit in R1 and R2.
    if zone in _HEIGHT_LIMIT_M:
        if _exact(app["height_m"]) > _HEIGHT_LIMIT_M[zone]:
            violations.append("A-6")

    # Article 7: in R1, front and side setbacks >= 1.0 m.
    if zone == "R1":
        if (_exact(app["setback_front_m"]) < 1
                or _exact(app["setback_side_m"]) < 1):
            violations.append("A-7")

    # Article 8: apartments with more than 10 dwellings need one parking
    # space per 3 dwellings, rounded up.
    units = app["dwelling_units"]
    if app["use"] == "apartment" and units > 10:
        required = -(-units // 3)  # ceiling division
        if app["parking_spaces"] < required:
            violations.append("A-8")

    # Article 9: approved if and only if no violation of Articles 2 to 8.
    return {"approved": not violations, "violations": violations}

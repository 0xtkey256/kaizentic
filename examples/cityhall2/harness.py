"""Shared Hypothesis strategies + helpers for Ordinance II permit-checker properties."""
from __future__ import annotations

import random

from hypothesis import strategies as st

__all__ = ["zones", "residential_zones", "lot_areas", "safe_apps", "with_", "violations_of", "ZONES"]

ZONES = ["R1", "R2", "C"]

#: one of "R1", "R2", "C"
zones = st.sampled_from(ZONES)

#: one of "R1", "R2"
residential_zones = st.sampled_from(["R1", "R2"])

#: lot area in m2, a multiple of 10 so percentages of it are whole numbers
lot_areas = st.integers(min_value=10, max_value=200).map(lambda x: x * 10)


def _safe(zone: str, lot: int, use: str, units: int) -> dict:
    units = units if use == "apartment" else (1 if use == "house" else 0)
    return {
        "zone": zone, "lot_area_m2": lot, "footprint_m2": lot // 5, "floor_area_m2": lot // 5,
        "basement_floor_area_m2": 0, "height_m": 6.0, "road_width_m": 16.0, "corner_lot": False,
        "fire_district": False, "fireproof": False, "historic_district": False,
        "setback_front_m": 3.0, "setback_side_m": 3.0, "use": use,
        "dwelling_units": units, "affordable_units": 0, "parking_spaces": units + 10,
    }


#: an application far inside every limit (20% coverage and floor area ratio, no basement, 6 m high,
#: 16 m road, 3 m setbacks, not corner/fire/historic, no affordable units, enough parking for any rule)
safe_apps = st.builds(
    _safe, zones, lot_areas, st.sampled_from(["house", "apartment", "shop", "office"]),
    st.integers(min_value=0, max_value=10))


def with_(app: dict, **changes) -> dict:
    """Copy of `app` with some fields changed: with_(app, height_m=12.5)."""
    out = dict(app)
    out.update(changes)
    return out


def violations_of(result: dict) -> set[str]:
    """The set of rule codes in a review result, e.g. {"A-2", "A-8"}."""
    return set(result.get("violations", []))


def probe_inputs(n: int = 800, seed: int = 0) -> list[tuple[str, tuple]]:
    """Deterministic sample of applications near and across every limit (for mutant equivalence)."""
    rng = random.Random(seed)
    calls = []
    for _ in range(n):
        zone = rng.choice(ZONES)
        lot = rng.randint(10, 200) * 10
        app = _safe(zone, lot, rng.choice(["house", "apartment", "shop", "office"]), rng.randint(0, 30))
        for _ in range(rng.randint(1, 4)):
            f = rng.choice(["cov", "far", "basement", "road", "height", "setback", "parking", "corner",
                            "fire", "historic", "affordable", "shop"])
            if f == "cov":
                app["footprint_m2"] = lot * rng.choice([40, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 100]) // 100
            elif f == "far":
                app["floor_area_m2"] = lot * rng.choice([90, 100, 120, 150, 200, 240, 250, 300, 400, 450, 500]) // 100
            elif f == "basement":
                app["basement_floor_area_m2"] = min(app["floor_area_m2"],
                                                    app["floor_area_m2"] * rng.choice([10, 25, 33, 34, 50, 100]) // 100)
            elif f == "road":
                app["road_width_m"] = rng.choice([2.0, 2.4, 2.5, 3.7, 4.0, 5.3, 6.0, 7.75, 8.0, 10.0, 11.4, 11.9, 12.0, 15.0])
            elif f == "height":
                app["height_m"] = rng.choice([9.9, 10.0, 10.1, 11.9, 12.0, 12.1, 15.0, 19.9, 20.0, 20.1, 30.0])
            elif f == "setback":
                app[rng.choice(["setback_front_m", "setback_side_m"])] = rng.choice([0.5, 0.99, 1.0, 1.5])
            elif f == "parking":
                app["use"] = "apartment"
                app["dwelling_units"] = rng.choice([9, 10, 11, 12, 13, 14, 20, 31])
                app["affordable_units"] = min(app["affordable_units"], app["dwelling_units"])
                app["parking_spaces"] = rng.randint(0, 12)
            elif f == "corner":
                app["corner_lot"] = True
            elif f == "fire":
                app["fire_district"] = rng.random() < 0.8
                app["fireproof"] = rng.random() < 0.8
            elif f == "historic":
                app["historic_district"] = True
            elif f == "affordable":
                app["use"] = "apartment"
                app["dwelling_units"] = max(app["dwelling_units"], rng.choice([5, 10, 11, 12, 14, 20]))
                app["affordable_units"] = rng.randint(0, app["dwelling_units"])
            else:  # shop / office parking
                app["use"] = rng.choice(["shop", "office"])
                app["dwelling_units"] = app["affordable_units"] = 0
                app["floor_area_m2"] = rng.choice([150, 200, 201, 250, 251, 300, 640])
                app["basement_floor_area_m2"] = min(app["basement_floor_area_m2"], app["floor_area_m2"])
                app["parking_spaces"] = rng.randint(0, 10)
        calls.append(("review", (app,)))
    return calls

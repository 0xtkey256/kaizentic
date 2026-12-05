"""Shared Hypothesis strategies + helpers for permit-checker properties."""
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
    return {
        "zone": zone, "lot_area_m2": lot, "footprint_m2": lot // 5, "floor_area_m2": lot // 5,
        "height_m": 6.0, "road_width_m": 16.0, "corner_lot": False,
        "setback_front_m": 3.0, "setback_side_m": 3.0, "use": use,
        "dwelling_units": units, "parking_spaces": units,
    }


#: an application far inside every limit (20% coverage and floor area ratio, 6 m high, 16 m road)
safe_apps = st.builds(
    _safe, zones, lot_areas, st.sampled_from(["house", "apartment", "shop", "office"]),
    st.integers(min_value=0, max_value=10))


def with_(app: dict, **changes) -> dict:
    """Copy of `app` with some fields changed: with_(app, height_m=12.5)."""
    out = dict(app)
    out.update(changes)
    return out


def violations_of(result: dict) -> set[str]:
    """The set of article codes in a review result, e.g. {"A-2", "A-6"}."""
    return set(result.get("violations", []))


def probe_inputs(n: int = 500, seed: int = 0) -> list[tuple[str, tuple]]:
    """Deterministic sample of applications near and across every limit (for mutant equivalence)."""
    rng = random.Random(seed)
    calls = []
    for _ in range(n):
        zone = rng.choice(ZONES)
        lot = rng.randint(10, 200) * 10
        app = _safe(zone, lot, rng.choice(["house", "apartment", "shop", "office"]), rng.randint(0, 30))
        for _ in range(rng.randint(1, 3)):
            field = rng.choice(["cov", "far", "road", "height", "setback", "parking", "corner"])
            if field == "cov":
                app["footprint_m2"] = lot * rng.choice([40, 50, 55, 60, 65, 70, 80, 85, 90, 95]) // 100
            elif field == "far":
                app["floor_area_m2"] = lot * rng.choice([90, 100, 150, 200, 250, 300, 400, 450]) // 100
            elif field == "road":
                app["road_width_m"] = float(rng.choice([2, 4, 5, 6, 8, 10, 11.9, 12, 15]))
            elif field == "height":
                app["height_m"] = rng.choice([9.9, 10.0, 10.1, 15.0, 19.9, 20.0, 20.1, 30.0])
            elif field == "setback":
                app[rng.choice(["setback_front_m", "setback_side_m"])] = rng.choice([0.5, 0.99, 1.0, 1.5])
            elif field == "parking":
                app["use"] = "apartment"
                app["dwelling_units"] = rng.choice([9, 10, 11, 12, 13, 14, 20, 31])
                app["parking_spaces"] = rng.randint(0, 12)
            else:
                app["corner_lot"] = True
        calls.append(("review", (app,)))
    return calls

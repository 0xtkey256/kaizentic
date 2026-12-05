# Adapter API: permit checker

The checker under test is imported as `impl` (`import impl`).

- `impl.review(app: dict) -> dict` — reviews one building permit application and returns
  `{"approved": bool, "violations": list[str]}`. Each violation is the article it breaks,
  written `"A-<article number>"`, e.g. `"A-2"` for Article 2.

An application `app` has these keys:

| Key | Type | Meaning |
| --- | --- | --- |
| `zone` | `"R1"`, `"R2"` or `"C"` | zoning district |
| `lot_area_m2` | int | lot area |
| `footprint_m2` | int | building footprint |
| `floor_area_m2` | int | total floor area, all floors |
| `height_m` | float | building height |
| `road_width_m` | float | width of the front road |
| `corner_lot` | bool | lot faces two roads |
| `setback_front_m`, `setback_side_m` | float | distance from wall to lot boundary |
| `use` | `"house"`, `"apartment"`, `"shop"`, `"office"` | building use |
| `dwelling_units` | int | number of dwellings (0 if none) |
| `parking_spaces` | int | parking spaces provided |

Shared strategies live in `harness.py` (`from harness import ...`). `safe_apps` produces applications that are
far inside every limit; a property should start from one and change only what its article is about.

# Adapter API: permit checker (Ordinance II)

The checker under test is imported as `impl` (`import impl`).

- `impl.review(app: dict) -> dict` reviews one building permit application and returns
  `{"approved": bool, "violations": list[str]}`. `violations` lists each broken rule once, by code:

| Code | Rule (as modified by the articles named) |
| --- | --- |
| `"A-2"` | coverage limit (Articles 2, 3 and 4) |
| `"A-5"` | floor area ratio limit of the zone (Articles 5 and 7) |
| `"A-6"` | floor area ratio limit of a narrow front road (Article 6) |
| `"A-8"` | height limit (Article 8, both sentences) |
| `"A-9"` | setbacks (Article 9) |
| `"A-10"` | parking (Article 10, both sentences) |

An application `app` has these keys:

| Key | Type | Meaning |
| --- | --- | --- |
| `zone` | `"R1"`, `"R2"` or `"C"` | zoning district |
| `lot_area_m2` | int | lot area |
| `footprint_m2` | int | building footprint |
| `floor_area_m2` | int | total floor area, all floors, basement included |
| `basement_floor_area_m2` | int | basement floor area (0 if none, never more than `floor_area_m2`) |
| `height_m` | float | building height |
| `road_width_m` | float | width of the front road |
| `corner_lot` | bool | lot faces two roads |
| `fire_district` | bool | lot is in a fire prevention district |
| `fireproof` | bool | building is fireproof construction |
| `historic_district` | bool | lot is in a historic district |
| `setback_front_m`, `setback_side_m` | float | distance from wall to lot boundary |
| `use` | `"house"`, `"apartment"`, `"shop"`, `"office"` | building use |
| `dwelling_units` | int | number of dwellings (0 if none) |
| `affordable_units` | int | how many of the dwellings are affordable units (never more than `dwelling_units`) |
| `parking_spaces` | int | parking spaces provided |

Shared strategies live in `harness.py` (`from harness import ...`). `safe_apps` produces applications that are
far inside every limit; a property should start from one and change only what its article is about.

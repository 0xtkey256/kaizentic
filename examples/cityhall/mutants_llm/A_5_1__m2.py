MUTANT = {"clause_id": "A-5.1", "operator": 'wrong-scope-zone-coefficient', "mutated_text": 'Where the front road is narrower than 12 m, the floor area ratio MUST NOT exceed the road width in metres multiplied by 40% in R1, and by 60% in R2 and C.', "provider": 'claude-code:claude-sonnet-5-5'}

import math

def apply(base):
    def review(app):
        if (app.get("zone") == "R2" and app["road_width_m"] < 12
                and app["lot_area_m2"] > 0):
            lot = app["lot_area_m2"]
            w = app["road_width_m"]
            fl = app["floor_area_m2"]
            lo = lot * w * 0.4
            hi = lot * w * 0.6
            if lo < fl <= hi + 1e-9:
                a = dict(app)
                a["floor_area_m2"] = int(math.floor(lo + 1e-9))
                return base.review(a)
        return base.review(app)
    return {"review": review}

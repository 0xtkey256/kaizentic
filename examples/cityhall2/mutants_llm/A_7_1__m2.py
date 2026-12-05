MUTANT = {"clause_id": "A-7.1", "operator": 'wrong-number-bonus-base', "mutated_text": 'An apartment building in R2 or C in which at least 20% of the dwelling units, rounded up to a whole unit, are affordable units MAY exceed the limit of Article 5 by 25 percentage points of floor area ratio.', "provider": 'claude-code:claude-sonnet-5-5'}

import math


def apply(base):
    def _a5_ok(app, floor):
        probe = dict(app)
        probe["affordable_units"] = 0
        probe["floor_area_m2"] = floor
        return "A-5" not in base.review(probe)["violations"]

    def review(app):
        res = base.review(app)
        units = app.get("dwelling_units", 0)
        aff = app.get("affordable_units", 0)
        if not (app.get("zone") in ("R2", "C")
                and app.get("use") == "apartment"
                and units > 0
                and aff >= math.ceil(units * 0.2)):
            return res
        lot = app["lot_area_m2"]
        bsmt = app.get("basement_floor_area_m2", 0)
        # find max floor area with no A-5 violation without the affordable bonus
        lo = bsmt - 1
        hi = bsmt + 1000 * max(lot, 1) + 1000
        if _a5_ok(app, bsmt):
            lo = bsmt
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if _a5_ok(app, mid):
                    lo = mid
                else:
                    hi = mid
        allowed = lo + 0.25 * lot
        v = [x for x in res["violations"] if x != "A-5"]
        if app["floor_area_m2"] > allowed:
            v.append("A-5")
            v.sort(key=lambda s: int(s.split("-")[1]))
        return {"approved": not v, "violations": v}

    return {"review": review}

MUTANT = {"clause_id": "A-3.1", "operator": 'additive-vs-multiplicative', "mutated_text": 'On a corner lot, the coverage limit of Article 2 MUST be increased by 10 percentage points.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def _has_a2(app):
        return "A-2" in base.review(app)["violations"]

    def _limit(app):
        lot = 10000
        probe = dict(app, corner_lot=False, lot_area_m2=lot)
        lo, hi = 0, lot * 3
        if not _has_a2(dict(probe, footprint_m2=hi)):
            return hi / lot
        # largest footprint with no A-2 violation
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if _has_a2(dict(probe, footprint_m2=mid)):
                hi = mid - 1
            else:
                lo = mid
        return lo / lot

    def _key(v):
        try:
            return int(v.split("-")[1])
        except Exception:
            return 10**9

    def review(app):
        res = base.review(app)
        if not app.get("corner_lot"):
            return res
        limit = _limit(app) + 0.10
        over = app["footprint_m2"] > limit * app["lot_area_m2"] + 1e-9
        viols = [v for v in res["violations"] if v != "A-2"]
        if over:
            viols.append("A-2")
            viols.sort(key=_key)
        return {"approved": not viols, "violations": viols}

    return {"review": review}

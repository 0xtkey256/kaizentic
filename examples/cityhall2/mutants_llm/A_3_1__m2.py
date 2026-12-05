MUTANT = {"clause_id": "A-3.1", "operator": 'wrong-unit-relative-increase', "mutated_text": 'On a corner lot, the coverage limit of Article 2 MUST be increased by 10 percent of that limit.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    order = ["A-2", "A-5", "A-6", "A-8", "A-9", "A-10"]

    def _passes(app, f):
        a = dict(app)
        a["footprint_m2"] = f
        return "A-2" not in base.review(a)["violations"]

    def _maxf(app):
        lot = app["lot_area_m2"]
        lo, hi = 0, max(lot * 3, 1)
        if not _passes(app, 0):
            return None
        if _passes(app, hi):
            return hi
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if _passes(app, mid):
                lo = mid
            else:
                hi = mid
        return lo

    def review(app):
        res = base.review(app)
        if not app.get("corner_lot"):
            return res
        lot = app["lot_area_m2"]
        nc = dict(app)
        nc["corner_lot"] = False
        m0 = _maxf(nc)
        if m0 is None or lot <= 0:
            return res
        k = None
        for kk in range(0, 301):
            if (kk * lot) // 100 == m0:
                k = kk
                break
        if k is None:
            return res
        violated = app["footprint_m2"] * 1000 > 11 * k * lot
        v = [c for c in res["violations"] if c != "A-2"]
        if violated:
            v.append("A-2")
        v.sort(key=lambda c: order.index(c) if c in order else len(order))
        return {"approved": not v, "violations": v}

    return {"review": review}

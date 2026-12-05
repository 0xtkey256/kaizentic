MUTANT = {"clause_id": "A-3.1", "operator": 'wrong-number', "mutated_text": 'On a corner lot, the coverage limit of Article 2 MUST be increased by 20%.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        if not app.get("corner_lot"):
            return res
        # Base allows limit*1.10 on corner lots; mutant allows limit*1.20.
        # Scale footprint by 1.10/1.20 so base's A-2 check reflects the 20% bonus.
        alt = dict(app)
        alt["footprint_m2"] = app["footprint_m2"] * 11 / 12
        alt_res = base.review(alt)
        a2 = "A-2" in alt_res["violations"]
        viols = list(res["violations"])
        had = "A-2" in viols
        if had and not a2:
            viols = [v for v in viols if v != "A-2"]
        elif a2 and not had:
            viols.insert(0, "A-2")
        out = dict(res)
        out["violations"] = viols
        out["approved"] = not viols
        return out

    return {"review": review}

MUTANT = {"clause_id": "A-2.1", "operator": 'wrong-number-swapped-zone-limits', "mutated_text": 'The building coverage MUST NOT exceed 50% in R1, 80% in R2 and 60% in C.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    orig = {"R1": 50, "R2": 60, "C": 80}
    mut = {"R1": 50, "R2": 80, "C": 60}

    def review(app):
        res = base.review(app)
        z = app["zone"]
        lot = app["lot_area_m2"]
        fp = app["footprint_m2"]
        orig_cov = fp * 100 > orig[z] * lot
        mut_cov = fp * 100 > mut[z] * lot
        if orig_cov == mut_cov:
            return res
        viols = list(res["violations"])
        probe = base.review(dict(app, footprint_m2=0))
        other = "A-2" in probe["violations"]
        if "A-2" in viols:
            idx = viols.index("A-2")
        else:
            idx = len(viols)
        viols = [v for v in viols if v != "A-2"]
        idx = min(idx, len(viols))
        if other or mut_cov:
            viols.insert(idx, "A-2")
        out = dict(res)
        out["violations"] = viols
        out["approved"] = not viols
        return out

    return {"review": review}

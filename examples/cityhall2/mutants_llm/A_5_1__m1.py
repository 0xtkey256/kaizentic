MUTANT = {"clause_id": "A-5.1", "operator": 'boundary-exceed-to-reach', "mutated_text": 'The floor area ratio MUST be less than 100% in R1, less than 200% in R2 and less than 400% in C.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        viols = list(res["violations"])
        if "A-5" in viols:
            return res
        # Detect an exact-boundary case (ratio == limit): shrinking the lot
        # infinitesimally pushes the ratio over the limit only in that case.
        probe = dict(app)
        probe["lot_area_m2"] = app["lot_area_m2"] * (1 - 1e-9)
        r2 = base.review(probe)
        if "A-5" in r2["violations"]:
            viols.append("A-5")
            return {"approved": False, "violations": viols}
        return res

    return {"review": review}

MUTANT = {"clause_id": "A-2.1", "operator": 'boundary-exceed-to-reach', "mutated_text": 'The building coverage MUST be less than 50% in R1, less than 60% in R2 and less than 80% in C.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    N = 10 ** 6

    def review(app):
        r = base.review(app)
        viol = list(r["violations"])
        if "A-2" in viol:
            return r
        probe = dict(app)
        probe["footprint_m2"] = app["footprint_m2"] * N + 1
        probe["lot_area_m2"] = app["lot_area_m2"] * N
        # Coverage exactly at the limit passes the base check but fails the
        # probe, which nudges the ratio just above the limit.
        if "A-2" in base.review(probe)["violations"]:
            viol.append("A-2")
            return {"approved": False, "violations": viol}
        return r

    return {"review": review}

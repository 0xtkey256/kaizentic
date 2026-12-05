MUTANT = {"clause_id": "A-2.1", "operator": 'boundary-exceed-to-reach', "mutated_text": 'The building coverage MUST be less than 50% in R1, less than 60% in R2 and less than 80% in C.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    limits = {"R1": 50, "R2": 60, "C": 80}

    def review(app):
        res = base.review(app)
        limit = limits.get(app["zone"])
        if limit is not None and app["footprint_m2"] * 100 == limit * app["lot_area_m2"]:
            violations = list(res["violations"])
            if "A-2" not in violations:
                violations.append("A-2")
            return {"approved": False, "violations": violations}
        return res

    return {"review": review}

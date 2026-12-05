MUTANT = {"clause_id": "A-6.1", "operator": 'boundary-exceed-to-reach', "mutated_text": 'The building height MUST be less than 10 m in R1 and less than 20 m in R2.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        violations = list(res["violations"])
        zone = app.get("zone")
        h = app.get("height_m")
        limit = {"R1": 10, "R2": 20}.get(zone)
        if limit is not None and h == limit and "A-6" not in violations:
            violations.append("A-6")
        return {"approved": len(violations) == 0 and res["approved"] or False
                if violations else res["approved"],
                "violations": violations}

    return {"review": review}

MUTANT = {"clause_id": "A-7.1", "operator": 'boundary-strict-inequality', "mutated_text": 'In R1, the front setback and the side setback MUST each be greater than 1.0 m.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        violations = list(res.get("violations", []))
        if app.get("zone") == "R1" and (
            app.get("setback_front_m") == 1.0 or app.get("setback_side_m") == 1.0
        ):
            if "A-7" not in violations:
                violations.append("A-7")
        return {"approved": len(violations) == 0 and bool(res.get("approved", True)) or (len(violations) == 0 and False), "violations": violations}

    return {"review": review}

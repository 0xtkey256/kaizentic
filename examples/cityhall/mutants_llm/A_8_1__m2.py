MUTANT = {"clause_id": "A-8.1", "operator": 'threshold-boundary-exceed-to-reach', "mutated_text": 'An apartment building with 10 or more dwelling units MUST provide at least one parking space for every 3 dwelling units, rounded up.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        violations = list(res.get("violations", []))
        if (app.get("use") == "apartment"
                and app.get("dwelling_units") == 10
                and app.get("parking_spaces", 0) < 4
                and "A-8" not in violations):
            violations.append("A-8")
        return {"approved": not violations, "violations": violations}

    return {"review": review}

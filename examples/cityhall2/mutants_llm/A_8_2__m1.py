MUTANT = {"clause_id": "A-8.2", "operator": 'boundary-exceed-to-reach', "mutated_text": 'In a historic district, the building height MUST be less than 12 m in any zone.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        if app.get("historic_district") and app.get("height_m") == 12 and "A-8" not in res["violations"]:
            violations = list(res["violations"]) + ["A-8"]
            return {"approved": False, "violations": violations}
        return res

    return {"review": review}

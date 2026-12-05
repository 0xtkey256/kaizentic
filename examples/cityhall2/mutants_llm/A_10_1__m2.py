MUTANT = {"clause_id": "A-10.1", "operator": 'threshold-affordable-half-weighted', "mutated_text": 'An apartment building with more than 10 dwelling units MUST provide at least one parking space for every 3 dwelling units, rounded up, where each affordable unit counts as half a dwelling unit when computing the number of spaces and when applying the threshold of 10 units.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        if (app.get("use") == "apartment"
                and app["dwelling_units"] > 10
                and app["dwelling_units"] - app["affordable_units"] / 2 <= 10
                and "A-10" in res["violations"]):
            v = [c for c in res["violations"] if c != "A-10"]
            return {"approved": not v, "violations": v}
        return res

    return {"review": review}

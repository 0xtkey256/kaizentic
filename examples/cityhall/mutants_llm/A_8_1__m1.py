MUTANT = {"clause_id": "A-8.1", "operator": 'rounding-up-to-down', "mutated_text": 'An apartment building with more than 10 dwelling units MUST provide at least one parking space for every 3 dwelling units, rounded down.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        r = base.review(app)
        v = [x for x in r["violations"] if x != "A-8"]
        units = app["dwelling_units"]
        if units > 10 and app["parking_spaces"] < units // 3:
            v.append("A-8")
        return {"approved": not v, "violations": v}

    return {"review": review}

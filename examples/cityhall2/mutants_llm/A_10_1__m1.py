MUTANT = {"clause_id": "A-10.1", "operator": 'rounding-up-to-down', "mutated_text": 'An apartment building with more than 10 dwelling units MUST provide at least one parking space for every 3 dwelling units, rounded down, where each affordable unit counts as half a dwelling unit when computing the number of spaces (the threshold of 10 units counts every unit in full).', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        if app.get("use") == "apartment" and app["dwelling_units"] > 10:
            d = app["dwelling_units"]
            a = app["affordable_units"]
            num = 2 * d - a
            ceil_req = -(-num // 6)
            floor_req = num // 6
            p = app["parking_spaces"]
            if floor_req <= p < ceil_req and "A-10" in res["violations"]:
                v = [x for x in res["violations"] if x != "A-10"]
                return {"approved": not v, "violations": v}
        return res

    return {"review": review}

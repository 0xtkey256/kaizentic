MUTANT = {"clause_id": "A-8.1", "operator": 'boundary-exceed-to-reach', "mutated_text": 'The building height MUST be less than 10 m in R1 and less than 20 m in R2.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    order = ["A-2", "A-5", "A-6", "A-8", "A-9", "A-10"]

    def review(app):
        res = base.review(app)
        if app.get("zone") not in ("R1", "R2"):
            return res
        viols = list(res["violations"])
        if "A-8" in viols:
            return res
        probe = dict(app)
        probe["height_m"] = app["height_m"] + 1e-9
        if "A-8" in base.review(probe)["violations"]:
            # height is exactly at the limit: the mutated clause requires strictly less
            viols.append("A-8")
            viols.sort(key=lambda c: order.index(c) if c in order else len(order))
            return {"approved": False, "violations": viols}
        return res

    return {"review": review}

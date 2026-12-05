MUTANT = {"clause_id": "A-4.1", "operator": 'wrong-number-bonus', "mutated_text": 'In a fire prevention district, the coverage limit of a fireproof building MUST be increased by a further 20 percentage points, and in zone C such a building has no coverage limit at all.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        if not (app.get("fire_district") and app.get("fireproof")) or app.get("zone") == "C":
            return res
        probe = dict(app)
        probe["footprint_m2"] = app["footprint_m2"] - app["lot_area_m2"] / 10
        pr = base.review(probe)
        rest = [v for v in res["violations"] if v != "A-2"]
        viol = (["A-2"] if "A-2" in pr["violations"] else []) + rest
        out = dict(res)
        out["violations"] = viol
        out["approved"] = not viol
        return out

    return {"review": review}

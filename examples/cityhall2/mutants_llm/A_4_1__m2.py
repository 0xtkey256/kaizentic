MUTANT = {"clause_id": "A-4.1", "operator": 'wrong-scope-zone', "mutated_text": 'In a fire prevention district, the coverage limit of a fireproof building MUST be increased by a further 10 percentage points, and in zone R2 such a building has no coverage limit at all.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    order = ["A-2", "A-5", "A-6", "A-8", "A-9", "A-10"]

    def review(app):
        res = base.review(app)
        if not (app.get("fire_district") and app.get("fireproof")):
            return res
        zone = app.get("zone")
        viol = [v for v in res["violations"] if v != "A-2"]
        if zone == "R2":
            pass  # no coverage limit in mutated version
        elif zone == "C":
            probe = dict(app)
            probe["fire_district"] = False  # fireproof-only limit (+10)
            lot = app["lot_area_m2"]
            probe["footprint_m2"] = app["footprint_m2"] * 10 - lot
            probe["lot_area_m2"] = lot * 10
            r = base.review(probe)
            if "A-2" in r["violations"]:
                viol.append("A-2")
        else:
            return res
        viol.sort(key=lambda c: order.index(c) if c in order else len(order))
        return {"approved": not viol, "violations": viol}

    return {"review": review}

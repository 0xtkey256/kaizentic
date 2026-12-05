MUTANT = {"clause_id": "A-3.1", "operator": 'wrong-number', "mutated_text": 'On a corner lot, the coverage limit of Article 2 MUST be increased by 20 percentage points.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    order = ["A-2", "A-5", "A-6", "A-8", "A-9", "A-10"]

    def review(app):
        res = base.review(app)
        if not app.get("corner_lot"):
            return res
        # Mutated: corner lot gets +20 points instead of +10, i.e. 10 extra points.
        # Probe base with the coverage ratio lowered by exactly 0.10 (integer arithmetic).
        probe = dict(app)
        probe["lot_area_m2"] = app["lot_area_m2"] * 10
        probe["footprint_m2"] = app["footprint_m2"] * 10 - app["lot_area_m2"]
        a2 = "A-2" in base.review(probe)["violations"]
        viols = [v for v in res["violations"] if v != "A-2"]
        if a2:
            viols.append("A-2")
        viols.sort(key=lambda c: order.index(c) if c in order else len(order))
        return {"approved": not viols, "violations": viols}

    return {"review": review}

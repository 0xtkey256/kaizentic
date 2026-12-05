MUTANT = {"clause_id": "A-9.1", "operator": 'boundary-strict-inequality', "mutated_text": 'In R1, the front setback and the side setback MUST each be greater than 1.0 m, except that the side setback rule does not apply to a corner lot.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    order = ["A-2", "A-5", "A-6", "A-8", "A-9", "A-10"]

    def review(app):
        res = base.review(app)
        viol = list(res["violations"])
        if app.get("zone") == "R1" and "A-9" not in viol:
            bad = app["setback_front_m"] == 1.0
            if app["setback_side_m"] == 1.0 and not app["corner_lot"]:
                bad = True
            if bad:
                viol.append("A-9")
                viol.sort(key=lambda c: order.index(c) if c in order else len(order))
        return {"approved": not viol, "violations": viol}

    return {"review": review}

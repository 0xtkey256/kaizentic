MUTANT = {"clause_id": "A-7.1", "operator": 'quantifier-each-to-either', "mutated_text": 'In R1, the front setback or the side setback MUST be at least 1.0 m.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        viol = list(res["violations"])
        if app.get("zone") == "R1":
            f = app["setback_front_m"] < 1.0
            s = app["setback_side_m"] < 1.0
            # mutated: violation only when both are short
            if (f != s) and "A-7" in viol:
                probe = dict(app, setback_front_m=100.0, setback_side_m=100.0)
                other = base.review(probe)
                if "A-7" not in other["violations"]:
                    viol = [v for v in viol if v != "A-7"]
        return {"approved": not viol, "violations": viol}

    return {"review": review}

MUTANT = {"clause_id": "A-9.1", "operator": 'exception-scope-widened-to-front-setback', "mutated_text": 'In R1, the front setback and the side setback MUST each be at least 1.0 m, except that neither the front setback rule nor the side setback rule applies to a corner lot.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        if app.get("zone") == "R1" and app.get("corner_lot"):
            alt = base.review(dict(app, setback_front_m=1e9))
            viols = [v for v in res["violations"] if v != "A-9"]
            if "A-9" in alt["violations"]:
                if "A-9" in res["violations"]:
                    viols = list(res["violations"])
                else:
                    viols.append("A-9")
            return {"approved": not viols, "violations": viols}
        return res
    return {"review": review}

MUTANT = {"clause_id": "A-5.1", "operator": 'boundary-narrower-to-at-most', "mutated_text": 'Where the front road is 12 m wide or narrower, the floor area ratio MUST NOT exceed the road width in metres multiplied by 40% in R1 and R2, and by 60% in C.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        if app.get("road_width_m") == 12:
            factor = 0.6 if app["zone"] == "C" else 0.4
            limit = app["lot_area_m2"] * 12 * factor
            if app["floor_area_m2"] > limit:
                viols = list(res["violations"])
                if "A-5" not in viols:
                    viols.append("A-5")
                return {"approved": False, "violations": viols}
        return res

    return {"review": review}

MUTANT = {"clause_id": "A-10.2", "operator": 'wrong-base-total-area', "mutated_text": 'A shop or office with a total floor area over 200 m2 MUST provide one parking space for every 50 m2 of total floor area, rounded up.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        if app.get("use") in ("shop", "office") and app["floor_area_m2"] > 200:
            need = -(-app["floor_area_m2"] // 50)
            if app["parking_spaces"] < need and "A-10" not in res["violations"]:
                v = list(res["violations"]) + ["A-10"]
                return {"approved": False, "violations": v}
        return res

    return {"review": review}

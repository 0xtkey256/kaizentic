MUTANT = {"clause_id": "A-10.2", "operator": 'rounding-up-to-down', "mutated_text": 'A shop or office with a total floor area over 200 m2 MUST provide one parking space for every 50 m2 of total floor area above 200 m2, rounded down.', "provider": 'claude-code:claude-sonnet-5-5'}

import math


def apply(base):
    def review(app):
        res = base.review(app)
        if app.get("use") in ("shop", "office") and app["floor_area_m2"] > 200:
            big = dict(app)
            big["parking_spaces"] = app["parking_spaces"] + 10**6
            other = "A-10" in base.review(big)["violations"]
            req = (app["floor_area_m2"] - 200) // 50
            bad = other or app["parking_spaces"] < req
            viol = [v for v in res["violations"] if v != "A-10"]
            if bad:
                viol.append("A-10")
            res = dict(res)
            res["violations"] = viol
            res["approved"] = not viol
        return res

    return {"review": review}

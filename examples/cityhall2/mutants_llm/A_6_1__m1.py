MUTANT = {"clause_id": "A-6.1", "operator": 'rounding-down-to-up', "mutated_text": 'Where the front road is narrower than 12 m, the floor area ratio MUST NOT exceed the road width multiplied by 40% in R1 and R2 and by 60% in C, with the road width first rounded up to the nearest 0.5 m.', "provider": 'claude-code:claude-sonnet-5-5'}

import math


def apply(base):
    def review(app):
        r = base.review(app)
        w = app["road_width_m"]
        if w >= 12:
            return r
        w2 = math.ceil(w * 2) / 2
        if w2 >= 12:
            return r
        r2 = base.review(dict(app, road_width_m=w2))
        viol = [v for v in r["violations"] if v != "A-6"]
        if "A-6" in r2["violations"]:
            viol.append("A-6")
        return {"approved": not viol, "violations": viol}

    return {"review": review}

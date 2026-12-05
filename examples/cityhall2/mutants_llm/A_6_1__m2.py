MUTANT = {"clause_id": "A-6.1", "operator": 'boundary-narrower-to-at-most', "mutated_text": 'Where the front road is 12 m or narrower, the floor area ratio MUST NOT exceed the road width multiplied by 40% in R1 and R2 and by 60% in C, with the road width first rounded down to the nearest 0.5 m.', "provider": 'claude-code:claude-sonnet-5-5'}

from fractions import Fraction


def apply(base):
    def review(app):
        res = base.review(app)
        if app.get("road_width_m") != 12:
            return res
        # Emulate the A-6 check at width 12 by using base's 11.5 m limit
        # with the lot area scaled so the ratio limit becomes 12 * factor.
        alt = dict(app)
        alt["road_width_m"] = 11.5
        alt["lot_area_m2"] = Fraction(app["lot_area_m2"]) * 23 / 24
        try:
            a6 = "A-6" in base.review(alt)["violations"]
        except Exception:
            return res
        viol = [v for v in res["violations"] if v != "A-6"]
        if a6:
            viol.append("A-6")
        out = dict(res)
        out["violations"] = viol
        out["approved"] = not viol
        return out

    return {"review": review}

MUTANT = {"clause_id": "A-7.1", "operator": 'rounding-up-to-down', "mutated_text": 'An apartment building in R2 or C in which at least 20% of the dwelling units, rounded down to a whole unit, are affordable units MAY exceed the limit of Article 5 by 25% of that limit.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        n = app.get("dwelling_units", 0)
        a = app.get("affordable_units", 0)
        if app.get("use") == "apartment" and app.get("zone") in ("R2", "C"):
            need_up = -(-n // 5)
            need_down = n // 5
            if need_down <= a < need_up:
                mod = dict(app)
                mod["affordable_units"] = need_up
                alt = base.review(mod)
                has_a5 = "A-5" in alt["violations"]
                viol = [v for v in res["violations"] if v != "A-5"]
                if has_a5:
                    viol.append("A-5")
                    order = {v: i for i, v in enumerate(alt["violations"])}
                    viol.sort(key=lambda v: order.get(v, 999))
                return {"approved": not viol, "violations": viol}
        return res

    return {"review": review}

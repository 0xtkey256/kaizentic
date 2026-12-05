MUTANT = {"clause_id": "A-4.1", "operator": 'boundary-exceed-to-reach', "mutated_text": 'The floor area ratio MUST be less than 100% in R1, less than 200% in R2 and less than 400% in C.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    limits = {"R1": 100, "R2": 200, "C": 400}

    def review(app):
        res = base.review(app)
        viols = [v for v in res["violations"] if v != "A-4"]
        orig_had = "A-4" in res["violations"]
        limit = limits[app["zone"]]
        mutated_viol = app["floor_area_m2"] * 100 >= limit * app["lot_area_m2"]
        if mutated_viol:
            if orig_had:
                viols = list(res["violations"])
            else:
                viols.append("A-4")

                def key(v):
                    try:
                        return int(v.split("-")[1].split(".")[0])
                    except Exception:
                        return 0
                viols.sort(key=key)
        out = dict(res)
        out["violations"] = viols
        out["approved"] = not viols
        return out

    return {"review": review}

MUTANT = {"clause_id": "A-8.2", "operator": 'wrong-number', "mutated_text": 'In a historic district, the building height MUST NOT exceed 15 m in any zone.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        h = app.get("height_m")
        if app.get("historic_district") and h is not None and 12 < h <= 15:
            alt = base.review(dict(app, historic_district=False))
            keep = "A-8" in alt["violations"]
            viol = []
            placed = False
            for v in res["violations"]:
                if v == "A-8":
                    if keep:
                        viol.append(v)
                    placed = True
                else:
                    viol.append(v)
            if keep and not placed:
                viol.append("A-8")
            return {"approved": not viol, "violations": viol}
        return res

    return {"review": review}

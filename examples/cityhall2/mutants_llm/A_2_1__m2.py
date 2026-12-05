MUTANT = {"clause_id": "A-2.1", "operator": 'wrong-number-swap-zone-limits', "mutated_text": 'The building coverage MUST NOT exceed 50% in R1, 80% in R2 and 60% in C.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        zone = app.get("zone")
        if zone not in ("R2", "C"):
            return res
        other = dict(app)
        other["zone"] = "C" if zone == "R2" else "R2"
        alt = base.review(other)
        viol = [v for v in res["violations"] if v != "A-2"]
        if "A-2" in alt["violations"]:
            viol.append("A-2")
        order = ["A-2", "A-5", "A-6", "A-8", "A-9", "A-10"]
        viol.sort(key=lambda v: order.index(v) if v in order else len(order))
        return {"approved": not viol, "violations": viol}

    return {"review": review}

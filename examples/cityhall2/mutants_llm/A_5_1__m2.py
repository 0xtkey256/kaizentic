MUTANT = {"clause_id": "A-5.1", "operator": 'wrong-number-swapped-zone-limits', "mutated_text": 'The floor area ratio MUST NOT exceed 100% in R1, 400% in R2 and 200% in C.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    order = ["A-2", "A-5", "A-6", "A-8", "A-9", "A-10"]
    swap = {"R2": "C", "C": "R2"}

    def review(app):
        res = base.review(app)
        zone = app.get("zone")
        if zone not in swap:
            return res
        alt = dict(app)
        alt["zone"] = swap[zone]
        alt_res = base.review(alt)
        viol = [v for v in res["violations"] if v != "A-5"]
        if "A-5" in alt_res["violations"]:
            viol.append("A-5")
        viol.sort(key=lambda v: order.index(v) if v in order else len(order))
        return {"approved": not viol, "violations": viol}

    return {"review": review}

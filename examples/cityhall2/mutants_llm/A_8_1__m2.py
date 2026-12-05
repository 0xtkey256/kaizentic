MUTANT = {"clause_id": "A-8.1", "operator": 'swapped-zone-limits', "mutated_text": 'The building height MUST NOT exceed 20 m in R1 and 10 m in R2.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        orig = base.review(app)
        zone = app.get("zone")
        if zone not in ("R1", "R2"):
            return orig
        swapped = dict(app)
        swapped["zone"] = "R2" if zone == "R1" else "R1"
        alt = base.review(swapped)
        codes = set(v for v in orig["violations"] if v != "A-8")
        if "A-8" in alt["violations"]:
            codes.add("A-8")
        order = ["A-2", "A-5", "A-6", "A-8", "A-9", "A-10"]
        violations = [c for c in order if c in codes]
        violations += [c for c in orig["violations"] if c not in order and c in codes]
        return {"approved": not violations, "violations": violations}

    return {"review": review}

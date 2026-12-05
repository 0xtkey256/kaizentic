MUTANT = {"clause_id": "A-4.1", "operator": 'wrong-number-zone-swap', "mutated_text": 'The floor area ratio MUST NOT exceed 100% in R1, 400% in R2 and 200% in C.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    orig = {"R1": 100, "R2": 200, "C": 400}
    mut = {"R1": 100, "R2": 400, "C": 200}

    def review(app):
        res = base.review(app)
        violations = list(res.get("violations", []))
        floor = app["floor_area_m2"] * 100
        lot = app["lot_area_m2"]
        z = app["zone"]
        was = floor > orig[z] * lot
        now = floor > mut[z] * lot
        if was and not now:
            violations = [v for v in violations if v != "A-4"]
        elif now and not was and "A-4" not in violations:
            violations.append("A-4")
        return {"approved": not violations, "violations": violations}

    return {"review": review}

MUTANT = {"clause_id": "A-6.1", "operator": 'wrong-zone-limit-swap', "mutated_text": 'The building height MUST NOT exceed 20 m in R1 and 10 m in R2.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        violations = list(res.get("violations", []))
        zone = app.get("zone")
        h = app.get("height_m")
        orig_limits = {"R1": 10, "R2": 20}
        mut_limits = {"R1": 20, "R2": 10}
        if zone in orig_limits:
            orig_bad = h > orig_limits[zone]
            mut_bad = h > mut_limits[zone]
            if orig_bad and not mut_bad:
                violations = [v for v in violations if v != "A-6"]
            elif mut_bad and not orig_bad:
                if "A-6" not in violations:
                    violations.append("A-6")
        out = dict(res)
        out["violations"] = violations
        out["approved"] = len(violations) == 0
        return out

    return {"review": review}

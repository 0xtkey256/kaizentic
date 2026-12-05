MUTANT = {"clause_id": "A-11.1", "operator": 'iff-to-only-if-dropped-violation-scope', "mutated_text": 'An application MUST be approved if and only if it violates none of Articles 2 to 9.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        result = base.review(app)
        violations = list(result["violations"])
        approved = not any(v != "A-10" for v in violations)
        out = dict(result)
        out["approved"] = approved
        out["violations"] = violations
        return out

    return {"review": review}

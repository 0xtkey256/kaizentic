MUTANT = {"clause_id": "A-9.1", "operator": 'narrow-article-range', "mutated_text": 'An application MUST be approved if and only if it violates none of Articles 2 to 7.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        res = base.review(app)
        violations = list(res["violations"])
        relevant = {"A-%d" % n for n in range(2, 8)}
        approved = not any(v in relevant for v in violations)
        out = dict(res)
        out["approved"] = approved
        out["violations"] = violations
        return out

    return {"review": review}

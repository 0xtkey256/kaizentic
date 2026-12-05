MUTANT = {"clause_id": "A-11.1", "operator": 'iff-weakened-to-violates-not-all', "mutated_text": 'An application MUST be approved if and only if it violates at most one of Articles 2 to 10.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        r = base.review(app)
        v = list(r["violations"])
        return {"approved": len(v) <= 1, "violations": v}
    return {"review": review}

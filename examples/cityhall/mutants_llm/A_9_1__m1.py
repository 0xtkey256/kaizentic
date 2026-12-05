MUTANT = {"clause_id": "A-9.1", "operator": 'iff-to-if-only', "mutated_text": 'An application MUST be approved if it violates none of Articles 2 to 8, and MAY be approved even if it violates one or more of them.', "provider": 'claude-code:claude-sonnet-5-5'}

def apply(base):
    def review(app):
        r = base.review(app)
        return {"approved": True, "violations": list(r["violations"])}
    return {"review": review}

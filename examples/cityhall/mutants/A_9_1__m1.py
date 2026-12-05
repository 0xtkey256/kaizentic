MUTANT = {"clause_id": "A-9.1", "operator": "weaken", "mutated_text": "An application MAY be approved when it violates only Article 8.", "provider": "fixture"}


def apply(base):
    def review(app):
        r = base.review(app)
        if r['violations'] == ['A-8']:
            return {'approved': True, 'violations': r['violations']}
        return r
    return {'review': review}

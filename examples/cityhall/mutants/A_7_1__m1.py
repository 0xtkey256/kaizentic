MUTANT = {"clause_id": "A-7.1", "operator": "drop", "mutated_text": "In R1, the front setback MUST be at least 1.0 m.", "provider": "fixture"}


def apply(base):
    def review(app):
        r = base.review(app)
        if app['setback_front_m'] >= 1.0:
            v = [x for x in r['violations'] if x != 'A-7']
            return {'approved': not v, 'violations': v}
        return r
    return {'review': review}

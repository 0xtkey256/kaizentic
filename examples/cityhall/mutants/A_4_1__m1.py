MUTANT = {"clause_id": "A-4.1", "operator": "weaken", "mutated_text": "The floor area ratio MUST NOT exceed 100% in R1, 300% in R2 and 400% in C.", "provider": "fixture"}


def apply(base):
    def review(app):
        r = base.review(app)
        if app['zone'] == 'R2' and app['floor_area_m2'] * 100 <= 300 * app['lot_area_m2']:
            v = [x for x in r['violations'] if x != 'A-4']
            return {'approved': not v, 'violations': v}
        return r
    return {'review': review}

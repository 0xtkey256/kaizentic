MUTANT = {"clause_id": "A-2.1", "operator": "weaken", "mutated_text": "The building coverage MUST NOT exceed 60% in R1, 60% in R2 and 80% in C.", "provider": "fixture"}


def apply(base):
    def review(app):
        r = base.review(app)
        if app['zone'] == 'R1' and not app['corner_lot'] and app['footprint_m2'] * 100 <= 60 * app['lot_area_m2']:
            v = [x for x in r['violations'] if x != 'A-2']
            return {'approved': not v, 'violations': v}
        return r
    return {'review': review}

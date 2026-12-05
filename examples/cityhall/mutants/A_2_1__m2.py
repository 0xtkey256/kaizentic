MUTANT = {"clause_id": "A-2.1", "operator": "negate", "mutated_text": "The building coverage MUST exceed 50% in R1, 60% in R2 and 80% in C.", "provider": "fixture"}


def apply(base):
    def review(app):
        r = base.review(app)
        v = [x for x in r['violations'] if x != 'A-2']
        if app['footprint_m2'] * 100 <= {'R1': 50, 'R2': 60, 'C': 80}[app['zone']] * app['lot_area_m2']:
            v.append('A-2')
        return {'approved': not v, 'violations': v}
    return {'review': review}

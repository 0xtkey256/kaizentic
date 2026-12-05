MUTANT = {"clause_id": "K-5.1", "operator": "negate", "mutated_text": "A test name built from a clause id and a variant number MUST NOT parse back to that clause id's slug and that variant."}

def apply(base):
    def parse_test_name(name):
        slug, variant = base.parse_test_name(name)
        if slug is None or variant is None:
            return (slug, variant)
        return (slug, variant + 1)

    return {"parse_test_name": parse_test_name}

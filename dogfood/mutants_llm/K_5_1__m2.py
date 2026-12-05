MUTANT = {"clause_id": "K-5.1", "operator": "weaken", "mutated_text": "A test name built from a clause id and a variant number MAY parse back to that clause id's slug and that variant."}

def apply(base):
    def parse_test_name(name):
        slug, variant = base.parse_test_name(name)
        if variant is not None and variant >= 10:
            return (None, None)
        return (slug, variant)

    return {"parse_test_name": parse_test_name}

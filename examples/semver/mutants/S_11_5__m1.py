MUTANT = {"clause_id": "S-11.5", "operator": "flip-order", "mutated_text": "Numeric identifiers MUST have higher precedence than non-numeric identifiers.", "provider": "fixture"}
from _semver_ref import ref_compare


def apply(base):
    return {"compare": lambda a, b: ref_compare(base.parse(a), base.parse(b), numeric_high=True)}

MUTANT = {"clause_id": "S-11.6", "operator": "flip-length", "mutated_text": "A shorter set of pre-release fields MUST have higher precedence than a longer set when all preceding identifiers are equal.", "provider": "fixture"}
from _semver_ref import ref_compare


def apply(base):
    return {"compare": lambda a, b: ref_compare(base.parse(a), base.parse(b), longer_lower=True)}

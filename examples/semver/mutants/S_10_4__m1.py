MUTANT = {"clause_id": "S-10.4", "operator": "ignored-considered", "mutated_text": "Build metadata MUST be considered when determining version precedence.", "provider": "fixture"}
from _semver_ref import ref_compare


def apply(base):
    return {"compare": lambda a, b: ref_compare(base.parse(a), base.parse(b), build_counts=True)}

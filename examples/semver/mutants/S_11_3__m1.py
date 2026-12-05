MUTANT = {"clause_id": "S-11.3", "operator": "numeric-lexical", "mutated_text": "Pre-release identifiers made only of digits MUST be compared lexically.", "provider": "fixture"}
from _semver_ref import ref_compare


def apply(base):
    return {"compare": lambda a, b: ref_compare(base.parse(a), base.parse(b), numeric_lexical=True)}

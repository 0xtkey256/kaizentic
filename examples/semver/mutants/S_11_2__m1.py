MUTANT = {"clause_id": "S-11.2", "operator": "negate", "mutated_text": "When major, minor and patch are equal, a pre-release version MUST NOT have lower precedence than a normal version.", "provider": "fixture"}
from _semver_ref import ref_compare


def apply(base):
    return {"compare": lambda a, b: ref_compare(base.parse(a), base.parse(b), prerelease_equal=True)}

MUTANT = {"clause_id": "S-7.1", "operator": "reset-kept", "mutated_text": "When the minor version is incremented, the patch version MUST be kept unchanged.", "provider": "fixture"}
from _semver_ref import ref_compare


def apply(base):
    def bump(s, part):
        if part == 'minor':
            p = base.parse(s)
            return f"{p['major']}.{p['minor'] + 1}.{p['patch']}"
        return base.bump(s, part)
    return {"bump": bump}

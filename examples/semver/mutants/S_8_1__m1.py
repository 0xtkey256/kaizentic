MUTANT = {"clause_id": "S-8.1", "operator": "reset-kept", "mutated_text": "When the major version is incremented, the minor version MUST be kept unchanged.", "provider": "fixture"}
from _semver_ref import ref_compare


def apply(base):
    def bump(s, part):
        if part == 'major':
            p = base.parse(s)
            return f"{p['major'] + 1}.{p['minor']}.0"
        return base.bump(s, part)
    return {"bump": bump}

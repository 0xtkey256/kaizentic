MUTANT = {"clause_id": "S-6.1", "operator": "weaken", "mutated_text": "When the patch version is incremented, the major and minor versions MAY change.", "provider": "fixture"}
from _semver_ref import ref_compare


def apply(base):
    def bump(s, part):
        if part == 'patch':
            p = base.parse(s)
            return f"{p['major']}.{p['minor'] + 1}.{p['patch'] + 1}"
        return base.bump(s, part)
    return {"bump": bump}

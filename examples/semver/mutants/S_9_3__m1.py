MUTANT = {"clause_id": "S-9.3", "operator": "negate", "mutated_text": "Pre-release identifiers MAY be empty.", "provider": "fixture"}
from _semver_ref import ref_compare


def apply(base):
    def parse(s):
        if isinstance(s, str) and '-' in s:
            core, _, rest = s.partition('-')
            pre, plus, build = rest.partition('+')
            ids = [i for i in pre.split('.') if i]
            s = core + ('-' + '.'.join(ids) if ids else '') + plus + build
        return base.parse(s)
    return {"parse": parse}

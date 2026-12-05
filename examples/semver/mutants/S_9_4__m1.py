MUTANT = {"clause_id": "S-9.4", "operator": "negate", "mutated_text": "Numeric pre-release identifiers MAY have leading zeroes.", "provider": "fixture"}
from _semver_ref import ref_compare


def apply(base):
    import re
    def parse(s):
        if isinstance(s, str) and '-' in s:
            core, _, rest = s.partition('-')
            pre, plus, build = rest.partition('+')
            pre = '.'.join(re.sub(r'^0+(?=\d)', '', i) if i.isdigit() else i for i in pre.split('.'))
            s = core + '-' + pre + plus + build
        return base.parse(s)
    return {"parse": parse}

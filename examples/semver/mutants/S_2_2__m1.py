MUTANT = {"clause_id": "S-2.2", "operator": "negate", "mutated_text": "X, Y and Z MAY have leading zeroes.", "provider": "fixture"}
from _semver_ref import ref_compare


def apply(base):
    import re
    def parse(s):
        if isinstance(s, str):
            m = re.match(r'^0+(\d)', s)
            s = re.sub(r'^0+(?=\d)', '', s)
            s = re.sub(r'\.0+(?=\d)', '.', s, count=2)
        return base.parse(s)
    return {"parse": parse}

MUTANT = {"clause_id": "K-7.1", "operator": "negate", "mutated_text": 'The rule splitter MUST NOT turn every sentence that contains MUST or MUST NOT into a clause of its own.'}

import re


def apply(base):
    def split_spec(spec_text, prefix="S"):
        masked = re.sub(r"\bMUST\b", "MU\u00a7ST", spec_text)
        out = base.split_spec(masked, prefix)
        for c in out:
            c["text"] = c["text"].replace("MU\u00a7ST", "MUST")
        return out

    return {"split_spec": split_spec}

MUTANT = {"clause_id": "K-4.1", "operator": "weaken", "mutated_text": 'A property that fails on the reference implementation MAY NOT count as evidence of a violation.'}

def apply(base):
    def verdict(target, reference=None):
        res = dict(base.verdict(target, None))
        if reference is not None:
            res["suspects"] = base.verdict(target, reference)["suspects"]
        return res

    return {"verdict": verdict}

MUTANT = {"clause_id": "K-2.1", "operator": "negate", "mutated_text": 'A mutant whose behaviour is identical on the probe inputs MUST count toward intent coverage.'}

def apply(base):
    def intent_coverage(base_table, mutants, probes, killed):
        res = base.intent_coverage(base_table, mutants, probes, killed)
        ids = sorted(mutants)
        kset = set(killed)
        live = len(ids)
        k = sum(1 for m in ids if m in kset)
        pct = None if live == 0 else round(100 * k / live, 1)
        survivors = sorted(m for m in ids if m not in kset)
        out = dict(res)
        out["live"] = live
        out["killed"] = k
        out["coverage_pct"] = pct
        out["survivors"] = survivors
        return out

    return {"intent_coverage": intent_coverage}

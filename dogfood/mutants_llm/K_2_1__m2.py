MUTANT = {"clause_id": "K-2.1", "operator": "weaken", "mutated_text": 'A mutant whose behaviour is identical on the probe inputs MAY NOT count toward intent coverage.'}

def apply(base):
    def intent_coverage(base_table, mutants, probes, killed):
        r = base.intent_coverage(base_table, mutants, probes, killed)
        ks = set(killed)
        live = len(mutants)
        k = sum(1 for m in mutants if m in ks)
        pct = None if live == 0 else round(100 * k / live, 1)
        r = dict(r)
        r["live"] = live
        r["killed"] = k
        r["coverage_pct"] = pct
        r["survivors"] = sorted(m for m in mutants if m not in ks)
        return r

    return {"intent_coverage": intent_coverage}

MUTANT = {"clause_id": "K-3.1", "operator": "negate", "mutated_text": 'Intent coverage MUST NOT equal the number of killed live mutants divided by the number of live mutants.'}

def apply(base):
    def intent_coverage(base_table, mutants, probes, killed):
        r = dict(base.intent_coverage(base_table, mutants, probes, killed))
        p = r.get("coverage_pct")
        if p is not None:
            r["coverage_pct"] = round(p + 1, 1) if p < 100 else 99.0
        return r

    return {"intent_coverage": intent_coverage}

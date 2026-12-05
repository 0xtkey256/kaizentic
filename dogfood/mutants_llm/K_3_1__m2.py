MUTANT = {"clause_id": "K-3.1", "operator": "weaken", "mutated_text": 'Intent coverage MAY equal the number of killed live mutants divided by the number of live mutants.'}

def apply(base):
    def intent_coverage(base_table, mutants, probes, killed):
        r = dict(base.intent_coverage(base_table, mutants, probes, killed))
        live = r["live"]
        if live:
            total = live + len(r["equivalent"])
            r["coverage_pct"] = round(100 * r["killed"] / total, 1)
        return r

    return {"intent_coverage": intent_coverage}

MUTANT = {"clause_id": "K-6.1", "operator": "weaken", "mutated_text": 'A human decision MAY keep only the chosen variant of the decided clause.'}

def apply(base):
    def apply_decisions(prop_files, decisions):
        return list(prop_files)

    return {"apply_decisions": apply_decisions}

MUTANT = {"clause_id": "K-6.1", "operator": "negate", "mutated_text": 'A human decision MUST NOT keep only the chosen variant of the decided clause.'}

def apply(base):
    def apply_decisions(prop_files, decisions):
        return list(prop_files)

    return {"apply_decisions": apply_decisions}

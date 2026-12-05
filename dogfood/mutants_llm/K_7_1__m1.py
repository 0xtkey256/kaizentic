MUTANT = {"clause_id": "K-7.1", "operator": "negate", "mutated_text": 'The rule splitter MUST turn every sentence that contains MUST or MUST into a clause of its own.'}

def apply(base):
    # The mutated clause ("MUST or MUST") is behaviourally identical to the original:
    # every sentence containing "MUST NOT" also contains "MUST", so no function
    # needs to change.
    return {}

MUTANT = {"clause_id": "K-1.1", "operator": "weaken", "mutated_text": 'A repair MAY NOT be accepted if a property that passed before the repair fails after it.'}

def apply(base):
    def repair(clause_id, before, rounds):
        slug = base.clause_slug(clause_id)

        def is_clause(name):
            return base.parse_test_name(name)[0] == slug

        if not any(is_clause(n) and s == "failed" for n, s in before.items()):
            return {"rounds": [], "accepted_round": None,
                    "implementation_replaced": False, "fixed": True}

        out = []
        accepted_round = None
        for i, cand in enumerate(rounds):
            ctests = [s for n, s in cand.items() if is_clause(n)]
            fixed = bool(ctests) and all(s == "passed" for s in ctests)
            regs = sorted(n for n, s in before.items()
                          if s == "passed" and cand.get(n) in ("failed", "error"))
            accepted = fixed  # regressions no longer block acceptance
            out.append({"round": i + 1, "accepted": accepted,
                        "clause_fixed": fixed, "regressions": regs})
            if accepted:
                accepted_round = i + 1
                break
        return {"rounds": out, "accepted_round": accepted_round,
                "implementation_replaced": accepted_round is not None,
                "fixed": accepted_round is not None}

    return {"repair": repair}

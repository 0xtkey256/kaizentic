MUTANT = {"clause_id": "K-1.1", "operator": "negate", "mutated_text": 'A repair MUST be accepted if a property that passed before the repair fails after it.'}

def apply(base):
    def repair(clause_id, before, rounds):
        slug = base.clause_slug(clause_id)

        def belongs(name):
            return base.parse_test_name(name)[0] == slug

        if not any(s == "failed" for n, s in before.items() if belongs(n)):
            return {"rounds": [], "accepted_round": None,
                    "implementation_replaced": False, "fixed": True}

        out = []
        accepted_round = None
        for i, status in enumerate(rounds):
            ctests = [n for n in status if belongs(n)]
            clause_fixed = bool(ctests) and all(status[n] == "passed" for n in ctests)
            regressions = sorted(
                n for n, s in before.items()
                if s == "passed" and status.get(n) in ("failed", "error")
            )
            accepted = clause_fixed or bool(regressions)
            out.append({"round": i + 1, "accepted": accepted,
                        "clause_fixed": clause_fixed, "regressions": regressions})
            if accepted:
                accepted_round = i + 1
                break
        return {"rounds": out, "accepted_round": accepted_round,
                "implementation_replaced": accepted_round is not None,
                "fixed": accepted_round is not None}

    return {"repair": repair}

import rules as r


def outstanding(engine, borrower):
    return engine.borrowers[borrower].external + sum(
        x.amount if x.status == "OPEN" else x.balance
        for x in engine.listings.values()
        if x.borrower == borrower
    )


def capacity(engine, lender, loan):
    cap = r.TOTAL if lender.certified and lender.net_worth >= r.TOTAL else r.BASIC
    total, pair = lender.external, 0
    for x in engine.listings.values():
        amount = x.shares.get(lender.id, 0)
        total += amount
        if x.borrower == loan.borrower:
            pair += amount
    return pair, cap - total, r.PAIR - pair

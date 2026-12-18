from money import rounded


def report(e, op, key=None):
    if op == "PRINT_ESCROW":
        free = sum(map(e.free, e.lenders))
        total = e.book.balance("escrow")
        return dict(
            escrow=total,
            free=free,
            blocked=total - free,
            collection=e.book.balance("collection"),
        )
    if op == "PRINT_LEDGER":
        return [row for row in e.book.entries if key is None or row[-1] == key]
    if op == "PRINT_LISTING":
        x = e.listings[key]
        return dict(
            status=x.status,
            borrower=x.borrower,
            amount=x.amount,
            rate_bps=x.rate,
            shares=x.shares.copy(),
            emi=x.emi,
            due=x.due,
            late=x.late,
            frozen_interest=x.frozen,
        )
    if op == "PRINT_PORTFOLIO":
        lender = e.lenders[key]
        return dict(
            free=e.free(key),
            blocked=sum(lot.blocked for lot in lender.lots),
            external=lender.external,
            bank_net=e.book.balance("bank:" + key),
            positions={
                x.id: x.shares[key] for x in e.listings.values() if x.shares.get(key)
            },
        )
    if op == "PRINT_PLATFORM":
        funded = sum(
            x.balance
            for x in e.listings.values()
            if x.status in ("FUNDED", "ACTIVE", "DEFAULT")
        )
        return dict(
            funded=funded,
            funds=e.funds,
            fees=e.book.balance("fees"),
            leverage_bps=rounded(funded * 10000, e.funds) if e.funds else None,
        )
    raise ValueError("unknown report")

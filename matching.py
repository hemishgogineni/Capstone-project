from exposure import capacity, outstanding
import rules as r


def block(lender, amount):
    holds = []
    for lot in lender.lots:
        take = min(amount, lot.free)
        if take:
            lot.free -= take
            lot.blocked += take
            holds.append((lot, take))
            amount -= take
        if not amount:
            break
    assert amount == 0
    return holds


def release(holds, cancel=False):
    for lot, amount in holds:
        lot.blocked -= amount
        if cancel:
            lot.free += amount
    holds.clear()


def match(engine, x):
    r.require(x.status == "OPEN", 5, "listing is not open")
    r.require(outstanding(engine, x.borrower) <= r.BORROWER, 3, "borrower cap")
    candidates = []
    reasons = set()
    for k, lender in engine.lenders.items():
        pair, aggregate, room = capacity(engine, lender, x)
        if min(aggregate, room) < r.UNIT:
            reasons.add("BR-01" if aggregate < r.UNIT else "BR-02")
            continue
        limit = lender.limit - x.shares.get(k, 0)
        if x.rate > r.RATES[lender.grade] or limit < r.UNIT:
            reasons.add("BR-07")
            continue
        available = min(aggregate, room, limit, engine.free(k))
        if available >= r.UNIT:
            oldest = next(lot.time for lot in lender.lots if lot.free)
            candidates.append((pair, oldest, k, available))
    for _, _, k, available in sorted(candidates):
        take = min(x.amount - x.balance, available // r.UNIT * r.UNIT)
        x.holds.extend(block(engine.lenders[k], take))
        x.shares[k] = x.shares.get(k, 0) + take
        if x.balance == x.amount:
            x.status = "FUNDED"
            engine.queue("disburse", x.id, working=True)
            return
    if reasons:
        return "LIMITED " + " ".join(sorted(reasons))

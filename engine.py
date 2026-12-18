from dataclasses import replace
from datetime import date, datetime, timedelta

import matching
import rules as r
import schedule
from exposure import outstanding
from ledger import Ledger
from models import Lot, Listing
from money import add_months, fee, rounded, split
from reports import report
from rules import require

DAY = timedelta(days=1)


class Engine:
    def __init__(self):
        self.lenders, self.borrowers, self.listings = {}, {}, {}
        self.book = Ledger()
        self.pending = {}
        self.funds = 0
        self.today = self.last = None
        self.history = []

    def free(self, key):
        return sum(lot.free for lot in self.lenders[key].lots)

    def replay(self, cutoff):
        view = Engine()
        view.borrowers = self.borrowers.copy()
        view.lenders = {
            k: replace(lender, lots=[]) for k, lender in self.lenders.items()
        }
        view.listings = {
            k: Listing(k, x.borrower, x.amount, x.months, x.requested)
            for k, x in self.listings.items()
        }
        for event in self.history:
            if datetime.fromisoformat(event[0]) > cutoff:
                break
            view.command(*event)
        view.advance(cutoff.date())
        return view

    def command(self, stamp, op, *args):
        time = datetime.fromisoformat(stamp)
        if op.startswith("PRINT_"):
            cutoff = time if "T" in stamp else time.replace(hour=23, minute=59)
            if self.today and (
                time.date() < self.today or self.last and cutoff < self.last
            ):
                return report(self.replay(cutoff), op, *args)
            self.advance(time.date())
            return report(self, op, *args)
        if self.last and time < self.last:
            raise ValueError("transactions must be chronological")
        if self.today and time.date() < self.today:
            self.__dict__.update(vars(self.replay(time)))
        self.advance(time.date())
        self.last = time
        result = self.apply(time, op, *args)
        self.check()
        self.history.append((stamp, op, *args))
        return result

    def queue(self, kind, *args, working=False):
        when = self.today + DAY
        while working and when.weekday() >= 5:
            when += DAY
        self.pending.setdefault(when, []).append((kind, *args))

    def post(self, source, target, amount, ref):
        self.book.post(self.today, source, target, amount, ref)

    def advance(self, day):
        if self.today is None:
            self.today = day
        while self.today < day:
            self.today += DAY
            for kind, key, *args in self.pending.pop(self.today, []):
                if kind == "disburse":
                    x = self.listings[key]
                    matching.release(x.holds)
                    charge = fee(x.amount, r.ORIGINATION)
                    self.post("escrow", "fees", charge, key)
                    self.post(
                        "escrow", "borrower:" + x.borrower, x.amount - charge, key
                    )
                    schedule.start(x, self.today)
                elif kind == "withdraw":
                    holds, amount = args
                    matching.release(holds)
                    self.post("escrow", "bank:" + key, amount, key)
                else:
                    for lender, amount in args[0].items():
                        self.post("collection", "bank:" + lender, amount, key)
            assert self.book.balance("collection") == 0
            for x in self.listings.values():
                if x.status == "ACTIVE":
                    self.age(x)
                elif (
                    x.status == "OPEN"
                    and (self.today - date.fromisoformat(x.requested)).days >= r.EXPIRY
                ):
                    matching.release(x.holds, cancel=True)
                    x.shares.clear()
                    x.status = "CANCELLED"
            self.check()

    def age(self, x):
        days = (self.today - x.due).days
        if days > r.GRACE:
            x.late = max(r.MIN_LATE, fee(x.emi, r.LATE))
        if days >= r.DEFAULT:
            x.frozen = schedule.accrued(x, self.today)
            x.status = "DEFAULT"

    def apply(self, time, op, *args):
        if op in ("PROTECTION_FUND", "TOPUP_LENDER"):
            raise ValueError("BR-14 no lender guarantees")
        if op == "SET_PLATFORM_FUNDS":
            (value,) = args
            require(int(value) >= 0, 15, "negative funds")
            self.funds = int(value)
            return
        if op in ("LIST", "MATCH", "DEFAULT") and len(args) != 1:
            raise ValueError("expected one listing ID")
        if op in ("REPAY", "PREPAY") and len(args) > 2:
            raise ValueError("expected listing ID and optional amount")
        key, *rest = args
        if op in ("DEPOSIT", "WITHDRAW"):
            lender = self.lenders[key]
            (value,) = rest
            amount = int(value)
            require(
                lender.registered <= self.today.isoformat() and amount > 0,
                8,
                "invalid transfer",
            )
            if op == "DEPOSIT":
                lender.lots.append(Lot(time, amount))
                self.post("bank:" + key, "escrow", amount, key)
            else:
                idle = sum(
                    lot.free
                    for lot in lender.lots
                    if (self.today - lot.time.date()).days > r.IDLE
                )
                require(amount <= idle, 8, "insufficient idle funds")
                self.queue("withdraw", key, matching.block(lender, amount), amount)
            return
        x = self.listings[key]
        if op == "LIST":
            b = self.borrowers[x.borrower]
            require(
                x.status == "NEW"
                and b.registered <= x.requested == self.today.isoformat(),
                4,
                "invalid listing date or state",
            )
            require(
                r.MIN_LOAN <= x.amount <= r.MAX_LOAN
                and x.amount % r.UNIT == 0
                and r.MIN_TERM <= x.months <= r.MAX_TERM
                and b.grade in r.RATES,
                4,
                "invalid amount, term or grade",
            )
            require(outstanding(self, b.id) + x.amount <= r.BORROWER, 3, "borrower cap")
            x.rate, x.status = r.RATES[b.grade], "OPEN"
        elif op == "MATCH":
            return matching.match(self, x)
        elif op == "DEFAULT":
            require(x.status == "DEFAULT", 12, "requires 90 DPD")
        elif op == "RECOVER":
            (value,) = rest
            amount = int(value)
            require(x.status == "DEFAULT" and amount > 0, 13, "invalid recovery")
            agent = fee(amount, r.AGENT)
            net = amount - agent
            require(net <= x.balance + x.frozen, 13, "excess recovery")
            principal = min(net, x.balance)
            self.collect(x, principal, net - principal, agent=agent)
            x.frozen -= net - principal
            if not x.balance and not x.frozen:
                x.status = "CLOSED"
        elif op in ("PREPAY", "REPAY"):
            early = op == "PREPAY"
            rule = 16 if early else 10
            require(
                x.status == "ACTIVE" and (early or self.today >= x.due),
                rule,
                "loan not payable",
            )
            interest = schedule.accrued(x, self.today)
            principal = x.balance
            if not early and x.paid + 1 < x.months:
                principal = min(principal, x.emi - schedule.monthly(x))
            require(
                not rest or int(rest[0]) == principal + interest + x.late,
                rule,
                "incorrect payment",
            )
            self.collect(x, principal, interest, late=x.late)
            x.late = 0
            x.last_payment = self.today
            x.paid += 1
            if x.balance:
                x.due = add_months(x.start, x.paid + 1)
                self.age(x)
            else:
                x.status = "CLOSED"
        else:
            raise ValueError("unknown command")

    def collect(self, x, principal, interest, late=0, agent=0):
        weights = x.shares if x.balance else x.creditors
        if principal == x.balance and principal:
            x.creditors = weights.copy()
        service = 0 if x.status == "DEFAULT" else fee(interest, r.SERVICE)
        platform = service + rounded(late, 2)
        capital = split(principal, weights)
        income = split(interest + late - platform, weights)
        payments = {k: capital[k] + income[k] for k in weights}
        total = principal + interest + late + agent
        assert total == sum(payments.values()) + platform + agent
        self.post("borrower:" + x.borrower, "collection", total, x.id)
        self.post("collection", "agent", agent, x.id)
        self.post("collection", "fees", platform, x.id)
        for k in capital:
            x.shares[k] -= capital[k]
        self.queue("pay", x.id, payments)

    def check(self):
        lots = [lot for lender in self.lenders.values() for lot in lender.lots]
        assert all(min(lot.free, lot.blocked) >= 0 for lot in lots)
        assert self.book.balance("escrow") == sum(
            lot.free + lot.blocked for lot in lots
        )
        assert self.book.balance("collection") == sum(
            sum(args[0].values())
            for events in self.pending.values()
            for kind, _, *args in events
            if kind == "pay"
        )
        assert sum(self.book.balances.values()) == 0

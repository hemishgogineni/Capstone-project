from decimal import Decimal, ROUND_HALF_UP
from money import rounded, add_months


def start(x, day):
    rate = Decimal(x.rate) / 120000
    payment = x.amount * rate / (1 - (1 + rate) ** -x.months)
    x.emi = int(payment.to_integral_value(rounding=ROUND_HALF_UP))
    x.status, x.start, x.due = "ACTIVE", day, add_months(day, 1)


def monthly(x):
    return rounded(x.balance * x.rate, 120000)


def daily(x, days):
    return rounded(x.balance * x.rate * days, 3650000)


def accrued(x, day):
    anchor = add_months(x.start, x.paid)
    last = x.last_payment or x.start
    if day < x.due or last > anchor:
        return daily(x, (day - last).days)
    return monthly(x) + daily(x, (day - x.due).days)

from collections import Counter


class Ledger:
    def __init__(self):
        self.entries = []
        self.balances = Counter()

    def post(self, day, source, target, amount, ref):
        assert isinstance(amount, int) and amount >= 0
        if amount:
            self.entries.append((day.isoformat(), source, target, amount, ref))
            self.balances[source] -= amount
            self.balances[target] += amount

    def balance(self, account):
        return self.balances[account]

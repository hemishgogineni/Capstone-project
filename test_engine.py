import unittest
from engine import Engine
from models import Lender, Borrower, Listing
from money import split


class Cases(unittest.TestCase):
    def setUp(self):
        self.e = Engine()
        self.e.borrowers["B"] = Borrower("B", "Bob", "A", 0, "2025-01-01")

    def run_cmd(self, day, op, *args):
        return self.e.command("2025-" + day, op, *map(str, args))

    def deposit(self, name="L", amount=100000, external=0):
        self.e.lenders[name] = Lender(
            name, name, 0, False, external, "low", "D", 50000, "2025-01-01"
        )
        self.run_cmd("01-02", "DEPOSIT", name, amount)

    def match(self, amount=25000, key="X", day="01-02"):
        loan = Listing(key, "B", amount, 6, "2025-" + day)
        self.e.listings[key] = loan
        self.run_cmd(day, "LIST", key)
        self.run_cmd(day, "MATCH", key)
        return loan

    def test_pair_limit(self):
        self.deposit()
        self.match(49000)
        self.assertEqual(self.match(key="Y").shares, {"L": 1000})

    def test_uncertified_limit(self):
        self.deposit(external=1000000)
        self.assertEqual(self.match().shares, {})

    def test_expiry(self):
        for i in range(5):
            self.deposit(str(i), 49000 if i == 0 else 50000)
        x = self.match(250000)
        self.assertEqual(sum(x.shares.values()), 249000)
        self.run_cmd("01-09", "PRINT_ESCROW")
        self.assertEqual(x.status, "CANCELLED")
        self.assertEqual(self.e.free("0"), 49000)
        self.assertFalse(x.shares)

    def test_tie(self):
        self.deposit("Z")
        self.deposit("A")
        self.assertEqual(self.match().shares, {"A": 25000})

    def test_grace(self):
        self.deposit()
        self.match()
        self.match(key="Y")
        self.run_cmd("02-10", "REPAY", "X")
        self.assertEqual(self.e.book.balance("fees"), 1000 + 3)
        self.run_cmd("02-11", "REPAY", "Y")
        self.assertEqual(self.e.book.balance("fees"), 1006 + 250)

    def test_tiny_recovery(self):
        self.deposit()
        x = self.match()
        self.run_cmd("05-04", "RECOVER", "X", 1)
        self.assertEqual(x.status, "DEFAULT")
        self.assertEqual(sum(x.shares.values()), 24999)
        self.run_cmd("05-04", "RECOVER", "X", 3)
        self.assertEqual(self.e.book.balance("agent"), 1)
        self.assertEqual(sum(x.shares.values()), 24997)

    def test_idle(self):
        self.deposit()
        with self.assertRaisesRegex(ValueError, "BR-08"):
            self.run_cmd("02-01", "WITHDRAW", "L", 100)
        self.run_cmd("02-02", "WITHDRAW", "L", 100)
        self.assertEqual(self.e.free("L"), 99900)
        self.run_cmd("02-03", "PRINT_ESCROW")
        self.assertEqual(self.e.book.balance("escrow"), 99900)

    def test_prepay(self):
        self.deposit("A", 10000)
        self.deposit("B", 15000)
        self.match()
        self.run_cmd("01-03", "PREPAY", "X")
        self.assertEqual(self.e.book.balance("collection"), 25000)
        self.run_cmd("01-04", "PRINT_ESCROW")
        self.assertEqual(self.e.book.balance("collection"), 0)
        self.assertEqual(self.e.book.balance("bank:A"), 0)
        self.assertEqual(self.e.book.balance("bank:B"), 0)
        self.assertEqual(self.e.book.balance("fees"), 500)

    def test_history(self):
        self.deposit()
        self.match()
        self.run_cmd("01-06", "PRINT_PLATFORM")
        self.assertEqual(
            self.run_cmd("01-02", "PRINT_LISTING", "X")["status"], "FUNDED"
        )
        self.run_cmd("01-03", "PREPAY", "X")
        self.assertEqual(self.run_cmd("01-03", "PRINT_ESCROW")["collection"], 25000)
        self.assertEqual(self.run_cmd("01-04", "PRINT_ESCROW")["collection"], 0)

    def test_weekend(self):
        self.deposit()
        self.match(day="01-03")
        self.assertEqual(self.run_cmd("01-05", "PRINT_ESCROW")["blocked"], 25000)
        self.assertEqual(self.run_cmd("01-06", "PRINT_ESCROW")["blocked"], 0)

    def test_rounding(self):
        self.assertEqual(split(2, {"Z": 1, "A": 1, "M": 1}), {"A": 1, "M": 1, "Z": 0})

    def test_rejections(self):
        self.deposit()
        self.e.borrowers["B"].external = 975001
        with self.assertRaisesRegex(ValueError, "BR-03"):
            self.match()
        for op in ("TOPUP_LENDER", "PROTECTION_FUND"):
            with self.assertRaisesRegex(ValueError, "BR-14"):
                self.run_cmd("01-02", op, "L", 1)

    def test_term(self):
        self.deposit()
        x = self.match()
        for month in range(2, 8):
            self.run_cmd(f"{month:02}-03", "REPAY", "X")
        self.assertEqual((x.status, x.balance), ("CLOSED", 0))

    def test_default_waterfall(self):
        self.deposit("A", 10000)
        self.deposit("B", 15000)
        x = self.match()
        self.run_cmd("05-04", "DEFAULT", "X")
        frozen = x.frozen
        self.run_cmd("06-01", "RECOVER", "X", 31250)
        self.assertEqual((x.balance, x.frozen), (0, frozen))
        self.run_cmd("06-02", "RECOVER", "X", 100)
        self.assertEqual(x.frozen, frozen - 80)
        self.run_cmd("06-03", "PRINT_ESCROW")
        self.assertEqual(self.e.book.balance("bank:A"), 32)

    def test_intraday(self):
        self.deposit()
        self.run_cmd("01-02T10:00", "DEPOSIT", "L", 500)
        self.assertEqual(
            self.run_cmd("01-02T09:00", "PRINT_PORTFOLIO", "L")["free"], 100000
        )

    def test_original_lots(self):
        self.deposit(amount=15000)
        self.run_cmd("01-28", "DEPOSIT", "L", 5000)
        self.match(day="01-28")
        self.run_cmd("02-04", "WITHDRAW", "L", 15000)
        self.assertEqual(self.e.free("L"), 5000)

    def test_late_then_prepay(self):
        self.deposit()
        x = self.match()
        self.run_cmd("02-11", "REPAY", "X")
        self.run_cmd("02-11", "PREPAY", "X", x.balance)
        self.assertEqual(x.status, "CLOSED")

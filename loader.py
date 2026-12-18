import csv
from datetime import date, datetime
from pathlib import Path

from engine import Engine
from models import Lender, Borrower, Listing
from rules import RATES


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.reader(stream, skipinitialspace=True):
            if row and row[0].strip() and not row[0].startswith("#"):
                yield [value.strip() for value in row]


def load(folder):
    engine = Engine()
    for name, model, table in [
        ("lenders", Lender, engine.lenders),
        ("borrowers", Borrower, engine.borrowers),
        ("listings", Listing, engine.listings),
    ]:
        records = rows(Path(folder) / (name + ".csv"))
        next(records)
        for row in records:
            date.fromisoformat(row[-1])
            if name == "lenders":
                row[3] = {
                    "yes": True,
                    "true": True,
                    "1": True,
                    "no": False,
                    "false": False,
                    "0": False,
                    "": False,
                }[row[3].lower()]
                RATES[row[6]]
                numbers = (2, 4, 7)
            elif name == "borrowers":
                numbers = (3,)
            else:
                numbers = (2, 3)
            for i in numbers:
                row[i] = int(row[i])
                if row[i] < 0 and name != "listings":
                    raise ValueError("negative master data")
            if row[0] in table:
                raise ValueError("duplicate ID " + row[0])
            table[row[0]] = model(*row)
    return engine


def commands(folder):
    for row in rows(Path(folder) / "commands.txt"):
        stamp, op, *args = row
        datetime.strptime(stamp, "%Y-%m-%dT%H:%M" if "T" in stamp else "%Y-%m-%d")
        yield stamp, op, args

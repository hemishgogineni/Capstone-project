from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass
class Lot:
    time: datetime
    free: int
    blocked: int = 0


@dataclass
class Lender:
    id: str
    name: str
    net_worth: int
    certified: bool
    external: int
    appetite: str
    grade: str
    limit: int
    registered: str
    lots: list = field(default_factory=list)


@dataclass
class Borrower:
    id: str
    name: str
    grade: str
    external: int
    registered: str


@dataclass
class Listing:
    id: str
    borrower: str
    amount: int
    months: int
    requested: str
    status: str = "NEW"
    shares: dict = field(default_factory=dict)
    holds: list = field(default_factory=list)
    rate: int = 0
    start: date | None = None
    due: date | None = None
    emi: int = 0
    paid: int = 0
    late: int = 0
    frozen: int = 0
    last_payment: date | None = None
    creditors: dict = field(default_factory=dict)

    @property
    def balance(self):
        return sum(self.shares.values())

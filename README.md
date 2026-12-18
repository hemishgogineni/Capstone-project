# P2P Lending Platform Engine

PS-135 is a command-file simulation of the supplied NBFC-P2P rules. It runs in memory on Python 3.10+ with the standard library. It does not connect to banks or certify regulatory compliance.

```sh
python3 -m unittest -v
./demo.sh
python3 main.py data/sample
```

The last two commands run the same sample. Expect a ₹50,000 loan, a ₹4,442 EMI, an intentional BR-14 rejection and a final look back at ₹50,000 blocked before disbursal.

## Input

Pass a directory with the four files in [data/sample](data/sample). Keep the CSV header and column order shown there. Use unique string IDs, ISO dates, integer rupees and grades A–D. A certificate flag accepts yes/no, true/false or 1/0. The external balances are fixed declarations.

Each command is a CSV line beginning with YYYY-MM-DD or YYYY-MM-DDThh:mm, followed by the operation and its arguments. Submit transactions in time order. Reports can look back at any point in the processed input. Blank lines and lines beginning with # are ignored.

| Operation | Arguments in order |
|---|---|
| DEPOSIT, WITHDRAW | lender_id, amount |
| LIST, MATCH | listing_id |
| REPAY, PREPAY | listing_id, optional exact amount |
| DEFAULT | listing_id |
| RECOVER | listing_id, gross amount |
| SET_PLATFORM_FUNDS | amount |
| PROTECTION_FUND, TOPUP_LENDER | Any arguments trigger BR-14 |
| PRINT_PORTFOLIO | lender_id |
| PRINT_LISTING | listing_id |
| PRINT_LEDGER | Optional reference ID |
| PRINT_ESCROW, PRINT_PLATFORM | None |

LIST opens the CSV request. MATCH attempts funding and can be repeated while open. REPAY pays one due instalment. PREPAY clears the balance. Omit the payment amount to use the calculated total. DEFAULT confirms automatic default.

Reports print a timestamp, command and JSON. Ledger rows contain date, source, destination, rupees and reference (loan ID or cash-transfer lender ID). Portfolio bank_net measures payouts and withdrawals less deposits. Platform leverage uses basis points, where 10,000 means 1×. A failed business command prints REJECT and its rule ID. LIMITED identifies caps or mandates that restricted a match. Successful transactions otherwise produce no output.

See [design](docs/DESIGN.md) and [assumptions](docs/DECISION_LOG.md).

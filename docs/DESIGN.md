# PS-135 design

## Rule register

| ID | Behaviour |
|---|---|
| BR-01 | External and platform exposure together cannot exceed ₹10 lakh unless certified net worth reaches ₹50 lakh. The absolute ceiling is ₹50 lakh. |
| BR-02 | A lender can hold at most ₹50,000 across one borrower's loans. |
| BR-03 | Borrower external debt, funded principal and full open requests together cannot exceed ₹10 lakh. |
| BR-04 | Requests range from ₹25,000 to ₹5 lakh in ₹1,000 units for 6–36 months. Annual A/B/C/D rates are 1200/1500/1800/2200 bps. |
| BR-05 | Require full funding before day 7. Cancel incomplete listings and release their original lots. |
| BR-06 | Rank by borrower exposure, oldest available deposit time and lender ID. Fill sequentially to each binding limit in ₹1,000 units. |
| BR-07 | Apply regulatory caps before grade and per-loan mandates. |
| BR-08 | Escrow pays zero interest. Block commitments. Permit withdrawal only after 30 idle days and pay next day. |
| BR-09 | Disburse next working day after funding, retaining 200 bps of principal. |
| BR-10 | Collect monthly reducing-balance EMIs, retain 100 bps of interest and pay lenders pro rata next day. |
| BR-11 | After seven grace days charge the larger of ₹500 or 200 bps of EMI. Divide equally between platform and lenders. Contract interest continues. |
| BR-12 | Freeze interest and mark default at 90 days past due. |
| BR-13 | Deduct 2000 bps of gross recovery for the agent. Pay principal pro rata before frozen interest. |
| BR-14 | Protection fund capacity is zero. Reject guarantees and lender top-ups. |
| BR-15 | Report funded outstanding divided by own funds without imposing a limit. |
| BR-16 | Allow full early settlement without penalty. Distribute proceeds pro rata. |

## Module ownership

| Module | Responsibility |
|---|---|
| rules.py | Rule constants and rejection IDs |
| money.py | Integer rounding, splits and calendar arithmetic |
| models.py | Participants, lots and loan state |
| ledger.py | Paired account movements and balances |
| schedule.py | EMI and accrued interest |
| exposure.py | Aggregate, pair and borrower headroom |
| matching.py | Priority, commitments and lot release |
| engine.py | Clock, transaction lifecycle, replay and reconciliation |
| reports.py | Five readouts |
| loader.py | CSV and command-file format |
| main.py | CLI and output |

## Controls

A mandate expresses willingness to lend. It cannot authorize extra exposure. LIST reserves the entire borrower request once. MATCH checks that reservation, counts current commitments against each lender's aggregate and pair limits, then narrows the remaining capacity by mandate and available cash. This also prevents repeat matches from bypassing the loan limit.

Each posting subtracts from one account and adds to another. Blocking changes lot availability without moving cash. At each day boundary the engine settles queued transfers before ageing loans and expiring requests. It verifies a zero collection balance after settlement. After commands it checks pending payouts against collection, free plus blocked lots against escrow, nonnegative lots and zero net ledger balance.

For each lender, divide total rupees times outstanding principal by all outstanding principal. Keep the integer quotient and award leftover rupees by descending remainder, breaking ties by ascending string ID. For ₹2 shared equally by A, M and Z, A and M each receive ₹1. Split principal and net income separately so loan balances reconcile. Assert that lender payouts plus platform and agent charges equal the gross receipt.

Historical queries rebuild a fresh engine from the master records and replay successful transactions through the requested cutoff. This trades linear replay time for avoiding daily snapshots.

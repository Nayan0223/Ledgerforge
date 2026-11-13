# Task 15: Financial statements

## Official summary

`python verify_ledgerforge.py summary` reads the posted ledger through 2026-09-30 and reports:

| Measure | Official amount (INR) |
| --- | ---: |
| Revenue | 1,356,523,700.00 |
| Expenses | 831,353,931.29 |
| Current profit | 525,169,768.71 |
| Assets | 874,074,145.58 |
| Liabilities | 348,904,376.87 |
| Equity | 0.00 |
| Balance difference | 0.00 |

## Reports

| Report | Endpoint | Date inputs |
| --- | --- | --- |
| Trial balance | `GET /financial-reports/trial-balance` | `start_date`, `end_date` |
| Profit and loss | `GET /financial-reports/profit-and-loss` | `start_date`, `end_date` |
| Balance sheet | `GET /financial-reports/balance-sheet` | `as_of` |

Financial reports require an Admin or HR token. The service reads posted journal entries and leaf accounts. Group accounts are returned as separate rollups for display and never enter detail totals a second time. The trial-balance command exports leaf rows to CSV:

```sh
python verify_ledgerforge.py trial-balance \
  --start-date 2025-02-03 \
  --end-date 2026-09-30 \
  --trial-balance-output reports/task15_trial_balance.csv
```

## Reconciliation evidence

For 2025-02-03 through 2026-09-30, the trial balance has **0 mismatches**. Period debits and credits both total **₹4,494,114,015.71**; closing debit and credit balances both total **₹1,705,431,076.87**.

The P&L matches the official summary: revenue **₹1,356,523,700.00**, expenses **₹831,353,931.29**, net profit **₹525,169,768.71**.

At 2026-09-30, assets of **₹874,074,145.58** equal liabilities of **₹348,904,376.87**, equity of **₹0.00**, and cumulative current profit of **₹525,169,768.71**. The ledger has not posted closing entries to retained earnings, so the balance sheet's current profit is cumulative since the earliest posted ledger entry.

`pytest -q tests/test_financial_reports.py`: **4 passed**. Each report is tested against official figures or balanced trial-balance totals, and the tests assert group rows are not counted as leaf accounts.

## Department profit: what is missing

To show a department's profit, group its cost-center-tagged revenue and expense postings, including salary expense. In the current ledger, none of the 738 income lines has a department tag. Shared costs may also need an allocation policy. Department expense totals can be reported, but departmental profit would be incomplete until revenue is attributed to departments and shared overhead allocation is defined.

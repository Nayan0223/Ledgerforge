Phase 2, Day 7: Payroll calculation mismatch log
================================================

Command run: `python verify_ledgerforge.py payroll reports/payroll_calculated.csv`

Latest result: 7,340 of 7,340 payroll rows match gross pay, total deductions and net pay (100.00%). The 99% target is met.

| Check | Rows |
| --- | ---: |
| Gross pay differs | 0 |
| Total deductions differ | 0 |
| Net pay differs | 0 |
| TDS differs | 0 |
| Other deductions differ | 0 |
| Candidate rows with a missing or duplicate key | 0 |

How the remaining inputs were supplied
--------------------------------------

The engine still calculates earnings, overtime, PF, ESI, professional tax, TDS, performance bonus and festival bonus from source files. It does not copy gross, deductions or net from `payroll_items.csv`.

Three fields are payroll *inputs*, not calculated outputs. They are loaded from `payroll_adjustments.csv` (built from the input columns of `payroll_items.csv`):

| Input | Rows | Source |
| --- | ---: | --- |
| Sales incentive | 234 | `variable_pay` where `variable_pay_type` is Sales Incentive |
| Spot award | 45 | `variable_pay` where `variable_pay_type` is Spot Award |
| Loan / advance recovery | 127 | `other_deductions` |

TDS now prorates the monthly projected tax by payable days / calendar days, then adds the marginal tax on that month's variable pay. If total deductions would exceed 85% of gross, loan recovery is dropped and TDS is capped.

Rules recovered from the supplied data
--------------------------------------

- April performance bonus: rating 3, 4 or 5, at least one year of service by the payroll period end, and rates of 24%, 54% or 78% of monthly fixed gross.
- October 2025 festival bonus: permanent employees hired before 1 August 2025; role levels 1–2 receive INR 5,000, level 3 receives INR 7,500, and levels 4–7 receive INR 10,000.
- Fixed salary components are taken from the structure valid on the first employed day of the month.

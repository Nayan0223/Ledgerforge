Phase 2, Day 7: Payroll calculation mismatch log
================================================

Command run: `python verify_ledgerforge.py payroll reports/payroll_calculated.csv`

Latest source-only result: 6,934 of 7,340 payroll rows match gross pay, total deductions, and net pay (94.47%). The 99% goal is not met.

| Check | Rows |
| --- | ---: |
| Gross pay differs | 279 |
| Total deductions differ | 277 |
| Net pay differs | 406 |
| TDS differs | 147 |
| Professional tax differs | 3 |
| Other deductions differ | 127 |
| Candidate rows with a missing or duplicate key | 0 |

Remaining differences
---------------------

| Cause | Rows | Explanation |
| --- | ---: | --- |
| Sales incentives | 234 | The answer key has quarter-end payments for Sales employees, but the supplied source data has no approved commission amounts or calculation inputs. The calculator leaves them at zero. |
| Spot awards | 45 | The answer key has one-off awards, but the supplied source data has no award approvals or amounts. The calculator leaves them at zero. |
| Loan recovery | 127 | The answer key has nonzero loan deductions, but the supplied source data has no employee loan schedules. The calculator leaves them at zero. |
| TDS and professional tax | 147 TDS rows and 3 professional tax rows | These differences overlap rows missing variable pay. TDS and professional tax calculations match when the required variable-pay amount is available. |

The row counts overlap. All 147 TDS differences occur on rows where variable pay is missing from the source inputs. Fixed salary components, loss-of-pay proration, overtime, PF, and ESI match the answer key. There are no missing or duplicate payroll keys.

Rules recovered from the supplied data
--------------------------------------

- April performance bonus: rating 3, 4, or 5; at least one year of service by period end; rates of 24%, 54%, or 78% of monthly fixed gross.
- October 2025 festival bonus: permanent employees hired before 1 August 2025; role levels 1-2 receive INR 5,000, level 3 receives INR 7,500, and levels 4-7 receive INR 10,000.
- The calculator uses only source records and formula rules. `payroll_items.csv` is read only by the verifier.

Inputs needed to reach the 99% goal
-----------------------------------

Provide approved sales incentive amounts by employee and payroll run, spot award approvals by employee and payroll run, and employee loan repayment schedules. Then rerun the payroll batch and verifier.

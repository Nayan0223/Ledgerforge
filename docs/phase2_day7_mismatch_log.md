Phase 2, Day 7: Payroll calculation mismatch log
================================================

Command run: `python verify_ledgerforge.py payroll reports/payroll_calculated.csv`

Latest result: 6,253 of 7,340 payroll rows match gross pay, total deductions and net pay (85.19%). The 99% target is not met.

| Check | Rows |
| --- | ---: |
| Gross pay differs | 279 |
| Total deductions differ | 958 |
| Net pay differs | 1,087 |
| TDS differs | 839 |
| Other deductions differ | 127 |
| Candidate rows with a missing or duplicate key | 0 |

Remaining causes
----------------

| Cause | Rows or evidence | Explanation |
| --- | ---: | --- |
| Sales incentives | 234 answer-key rows | The files say these are paid at quarter ends but contain no sales targets, commission rates or approved incentive inputs. Invoice creators do not map to the incentive recipients in the relevant quarters. |
| Spot awards | 45 answer-key rows | The data set has no spot-award approvals or award amounts. Three of these rows also cross the professional-tax threshold, so the missing award changes both gross and deductions. |
| Tax withholding | 839 TDS differences | The engine projects fixed monthly pay across the financial year, divides projected annual tax by 12, and adds this month's marginal tax on variable pay. The workbook has no employee declarations, regime selections or year-to-date withholding schedule, so the official withholding cannot be reconstructed for every employee. |
| Loan recovery | 127 answer-key rows have nonzero `other_deductions` | The data dictionary describes a fixed EMI, but the supplied sheets contain no employee loan or advance schedule. |

The engine now applies the data-supported ESI rule using monthly fixed gross for eligibility and current gross for the contribution base. It matches the answer key's employee ESI field on all 7,340 rows. Professional tax matches except for the three rows affected by missing spot awards. Base salary components, loss-of-pay proration, overtime and PF match the answer key. The remaining field counts overlap, and the verifier requires exact decimal equality.

Rules recovered from the supplied data
--------------------------------------

- April performance bonus: rating 3, 4 or 5, at least one year of service by the payroll period end, and rates of 24%, 54% or 78% of monthly fixed gross. The rule matches all supplied performance-bonus rows.
- October 2025 festival bonus: permanent employees hired before 1 August 2025; role levels 1–2 receive INR 5,000, level 3 receives INR 7,500, and levels 4–7 receive INR 10,000. The rule matches all supplied festival-bonus rows.

The batch reads only source records and these calculation rules. `payroll_items.csv` is not an input to the calculator. Unit tests cover each calculation rule, including projected annual tax and marginal tax on variable pay.

Inputs still needed for the 99% target
--------------------------------------

Provide approved sales-incentive calculations, spot-award approvals and employee loan schedules. To reproduce TDS exactly, provide the employee tax selections/declarations and the official year-to-date withholding schedule or withholding instructions. Then rerun the batch and verifier.

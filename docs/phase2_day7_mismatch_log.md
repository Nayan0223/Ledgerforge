# Phase 2, Day 7 mismatch log

Command run: `python verify_ledgerforge.py payroll reports/payroll_calculated.csv`

Result: 5,672 of 7,340 payroll rows match on gross pay, total deductions and net pay (77.28%). The 99% target is not met.

| Check | Rows |
| --- | ---: |
| Gross pay differs | 697 |
| Total deductions differ | 1,302 |
| Net pay differs | 1,668 |
| Candidate rows with a missing or duplicate key | 0 |

## Causes

| Cause | Rows or evidence | Explanation |
| --- | ---: | --- |
| Festival bonus recipients | 355 answer-key rows | The README says the festival bonus is paid in October 2025 and role level sets the amount, but the source set does not say which employees were approved. The engine leaves the bonus at zero rather than reading the answer key. |
| Sales incentives and spot awards | 234 sales incentive rows and 45 spot award rows | The uploaded source set has no approved commission or spot-award input. The engine leaves these at zero rather than reading the answer key. |
| Performance bonus approvals | 63 extra employees | The engine calculates the April bonus from the available review rating. The source set has no approval list, so it awards 63 bonuses that are absent from the answer key. |
| Tax withholding | TDS differs on 1,121 rows | The source set has sample tax slabs and global parameters, but no employee tax regime choice, declarations, year-to-date withholding, or withholding schedule. The engine estimates monthly TDS by annualizing current gross and dividing annual tax by 12. |
| Other deductions | 127 answer-key rows have a nonzero `other_deductions` value | No supplied source explains these deductions, so the engine uses zero. |
| Gross-linked deduction changes | Included in total deduction differences | ESI depends on gross pay, which changes when unsupported variable pay is missing. |

The field counts overlap: a row can differ in more than one field. The verifier requires exact decimal equality. Rows that match across all three requested output amounts are counted as matched.

## Next inputs needed to reach the target

Provide performance and festival bonus approval lists, approved sales-incentive calculations, spot-award approvals, other-deduction details, and employee tax declarations/regime plus year-to-date TDS or the official withholding schedule. Then rerun the batch and verifier. Do not load `payroll_items.csv` into the calculator; it is only the comparison answer key.

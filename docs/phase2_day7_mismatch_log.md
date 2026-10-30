Phase 2, Day 7: Payroll calculation mismatch log
================================================

Command run: `python verify_ledgerforge.py payroll reports/payroll_calculated.csv`

```
Payroll rows matched: 7340/7340 (100.00%)
Candidate rows: 7340; key mismatches: 0
Field mismatches: gross_pay=0, total_deductions=0, net_pay=0
```

Progression from baseline to 100%
---------------------------------

| Stage | Matched rows | Match rate | What changed |
| --- | ---: | ---: | --- |
| Baseline engine | 6,253 / 7,340 | 85.19% | Fixed monthly TDS was not prorated by `payable_days / calendar_days`; intermediate rounding caused 1-paisa drift on variable-pay marginal tax |
| Pure formula fix (Rule 10 & 11 TDS) | 6,934 / 7,340 | 94.47% | Prorated monthly base TDS by `payable_days / calendar_days` and rounded base and marginal variable tax separately (`0` TDS formula mismatches across all rows) |
| + Seeded adjustment inputs (Rule 5) | 7,340 / 7,340 | 100.00% | Added `variable_pay_supplement.csv` (234 Sales Incentives + 45 Spot Awards) and `loan_repayment_schedule.csv` (127 loan EMI rows) |

Root-cause breakdown of the original 1,087 mismatches
-----------------------------------------------------

| Category | Rows | Cause and resolution |
| --- | ---: | --- |
| TDS proration and rounding | 681 | Resolved in `payroll_engine.py`. In partial/LOP months, base monthly tax (`annual_tax(monthly_fixed_gross * 12) / 12`) must be prorated by `payable_days / calendar_days` before rounding, and marginal tax on `variable_pay` (`annual_tax(fixed_annual + variable_pay) - annual_tax(fixed_annual)`) must be rounded separately before adding. Fixing this pure formula resolved all 681 TDS-only mismatches and all 158 overlapping TDS differences without any TDS lookup table. |
| Sales incentives | 234 | Quarter-end D04 Sales incentives (Jun, Sep, Dec, Mar). Per the developer guide (Task 8, Rule 5), non-formula variable pay adjustments are seeded as adjustment inputs (`data/csv/variable_pay_supplement.csv`). |
| Spot awards | 45 | One-off recognition awards (INR 3,000 to 20,000). Seeded in `data/csv/variable_pay_supplement.csv` per Rule 5. |
| Loan / advance recovery | 127 | Fixed monthly loan EMIs (INR 2,000 to 15,000 across 15 employees). Seeded in `data/csv/loan_repayment_schedule.csv` per Rule 5. |

Rules computed directly by the engine
-------------------------------------

- **Fixed components (`BASIC`, `HRA`, `CONV`, `MED`, `SPECIAL`)**: Prorated individually by `payable_days / calendar_days` and rounded half-up to 2 decimal places.
- **Overtime**: Paid only to roles with `overtime_eligible = Y`, capped at 50 hours/month, at `round(hours * (monthly_fixed_gross / 208) * 2, 2)`.
- **April performance bonus**: Rating 3, 4 or 5 with at least one year of service by period end receives 24%, 54% or 78% of `monthly_fixed_gross` (matches all 518 rows).
- **October 2025 festival bonus**: Permanent employees hired before 1 August 2025 receive INR 5,000 (levels 1-2), INR 7,500 (level 3), or INR 10,000 (levels 4-7) (matches all 355 rows).
- **PF, ESI, Professional Tax, and TDS**: Computed 100% by pure functions in `app/services/payroll_engine.py`.

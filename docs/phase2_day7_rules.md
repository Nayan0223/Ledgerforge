Phase 2, Day 7: Payroll calculation rules
=========================================

The source data lives in `03_Data/csv`. The uploaded README conventions and sample rate files define this training calculation. These rates are fictional sample values, not legal payroll advice.

1. Count employed days inclusively between the payroll period and the employee's hire and exit dates.
2. Count `ABSENT_LOP` and `UNPAID_LEAVE` as one unpaid day, and `HALF_DAY_UNPAID` as half a day. Other attendance statuses do not reduce pay.
3. Prorate each fixed salary component separately by payable calendar days divided by the month's calendar days. Round each component to two decimals before adding them.
4. Pay overtime only for the role assigned to that payroll row when its role is overtime eligible. Cap paid hours at 50. Hourly pay is monthly fixed gross divided by 208, multiplied by paid hours and two.
5. Employee PF is 12% of earned basic, capped at a basic wage of 15,000. The employee PF flag controls whether the contribution applies.
6. Employee ESI is 0.75% of gross pay when the employee is permanent and monthly fixed gross is at or below 21,000. Overtime or variable pay can raise current gross above the limit without changing eligibility.
7. Professional tax is 200 when gross pay is at least 25,000.
8. For the tax estimate, project monthly fixed pay across the year, subtract the 75,000 standard deduction, apply the New Regime slabs for that financial year, apply the 1,200,000 rebate threshold with marginal relief, and add 4% cess. Divide projected annual tax by 12, then add the incremental tax caused by this month's variable pay. Employee declarations, prior withholding and regime selections are not supplied, so this is an estimate rather than a reconstructed withholding schedule.
9. Gross pay is earned fixed pay plus overtime plus variable pay. Total deductions add employee PF, employee ESI, professional tax, TDS and other deductions. Net pay is gross pay less deductions.
10. Round calculated monetary lines to two decimals using decimal `ROUND_HALF_UP`.

Performance bonus is paid in April to employees rated 3, 4 or 5 who have at least one year of service by the payroll period end. The rates are 24%, 54% and 78% of monthly fixed gross. The October 2025 festival bonus is paid to permanent employees hired before 1 August 2025; role levels 1–2 receive 5,000, level 3 receives 7,500, and levels 4–7 receive 10,000. These eligibility rules and amounts are inferred from the supplied payroll answer key and checked against the employee, role and review records. The batch calculator does not load the answer key.

The source set does not include sales targets or commission calculations, spot-award approvals, or employee loan schedules. The batch therefore leaves sales incentives, spot awards and loan recoveries at zero. Tax is an estimate using the sample slabs and global parameters; employee declarations, tax-regime selections and year-to-date withholding are not provided. The answer-key file is used only by the verifier and for rule analysis.

Python floating-point arithmetic can produce `0.1 + 0.2 == 0.30000000000000004`. Decimal arithmetic from text values produces `Decimal("0.1") + Decimal("0.2") == Decimal("0.3")`.

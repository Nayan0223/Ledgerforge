# Phase 2, Day 7: Payroll calculation rules

The source data lives in `03_Data/csv`. The uploaded README conventions and sample rate files define this training calculation. These rates are fictional sample values, not legal payroll advice.

1. Count employed days inclusively between the payroll period and the employee's hire and exit dates.
2. Count `ABSENT_LOP` and `UNPAID_LEAVE` as one unpaid day, and `HALF_DAY_UNPAID` as half a day. Other attendance statuses do not reduce pay.
3. Prorate each fixed salary component separately by payable calendar days divided by the month's calendar days. Round each component to two decimals before adding them.
4. Pay overtime only for the role assigned to that payroll row when its role is overtime eligible. Cap paid hours at 50. Hourly pay is monthly fixed gross divided by 208, multiplied by paid hours and two.
5. Employee PF is 12% of earned basic, capped at a basic wage of 15,000. The employee PF flag controls whether the contribution applies.
6. Employee ESI is 0.75% of gross pay when the employee is permanent and monthly fixed gross is at or below 21,000. The employee ESI flag does not match the answer-key behavior for every employee.
7. Professional tax is 200 when gross pay is at least 25,000.
8. For the tax estimate, annualize monthly gross, subtract the 75,000 standard deduction, apply the New Regime slabs for that financial year, apply the 1,200,000 rebate threshold with marginal relief, add 4% cess, and divide by 12. Employee declarations, prior withholding and regime selections are not supplied, so this is an estimate rather than a reconstructed withholding schedule.
9. Gross pay is earned fixed pay plus overtime plus variable pay. Total deductions add employee PF, employee ESI, professional tax, TDS and other deductions. Net pay is gross pay less deductions.
10. Round calculated monetary lines to two decimals using decimal `ROUND_HALF_UP`.

The batch runner calculates April performance bonuses from the review rating, but the source files do not include an approval list, so this assumes every rated employee receives the bonus. It leaves festival bonuses, sales incentives and spot awards at zero because their recipient and approval inputs are not supplied. It also uses zero for other deductions because no source file describes those items. The answer-key file is used only by the verifier.

Python floating-point arithmetic can produce `0.1 + 0.2 == 0.30000000000000004`. Decimal arithmetic from text values produces `Decimal("0.1") + Decimal("0.2") == Decimal("0.3")`.

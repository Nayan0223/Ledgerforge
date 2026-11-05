# Task 14: Configurable tax rules and statutory reports

## How the payroll engine calculates tax

Task 7's batch engine reads the annual slabs, standard deduction, rebate threshold, cess, and contribution rates from `tax_slabs.csv`, `tax_parameters.csv`, and `statutory_rates.csv`. It projects annual taxable salary as `max(0, monthly fixed pay × 12 − standard deduction)`, applies the marginal rates, caps tax at the rebate threshold for marginal relief, adds cess, divides by 12, and prorates for payable days. Variable pay is taxed at the increase in projected annual tax.

The API loader now imports those CSV rules into `tax_slabs`, `tax_parameters`, and `statutory_rates` database tables. Each row is effective dated. Payroll selects the latest row effective on the run's period end. Slab edits create new versions; backdating is rejected. Processed payroll items remain snapshots, so later rule versions do not rewrite past runs.

For a database initialized from this change, run `alembic upgrade head` and then `python -m scripts.load_tax_rules` to load the configured input files into the rule tables without reloading employee or financial records. The existing full data loader also imports the rule rows during initial setup.

## Routes and access

| Route | Admin | HR | Employee |
| --- | --- | --- | --- |
| `GET /tax-rules/slabs` | Read | Read | 403 |
| `PATCH /tax-rules/slabs/{slab_id}` | Change rate, effective today or later | 403 | 403 |
| `GET /statutory-reports?period=YYYY-MM` | Read | Read | 403 |

Example change:

```json
{
  "rate_percent": "31",
  "effective_from": "2026-12-01",
  "note": "Annual budget update"
}
```

The December report includes employee and employer PF, employee and employer ESI, and TDS, broken down by employee and totaled for the month. It reads the processed payroll items, so report totals reconcile directly to payroll.

## Verification evidence

Using the sample payroll input for `EMP-0006` and the FY2026-27 top slab:

| Scenario | TDS |
| --- | ---: |
| 30% rate | ₹118,722.66 |
| 31% rate effective 2026-12-01 | ₹121,813.41 |

The slab was restored to 30% effective 2027-01-01 after the check. The September 2026 processed TDS value stayed unchanged. The test also confirms HR and Employee cannot change rates, HR can read the report, and each December report total equals the sum of its payroll-item rows.

Sample `GET /statutory-reports?period=2026-12` totals after the temporary 31% rate:

| Contribution/tax | Amount (INR) |
| --- | ---: |
| Employee PF | 732,583.92 |
| Employer PF | 732,583.92 |
| Total PF | 1,465,167.84 |
| Employee ESI | 574.36 |
| Employer ESI | 2,488.89 |
| Total ESI | 3,063.25 |
| TDS | 4,838,942.82 |

`pytest -q`: **70 passed**.

## Old and new regime design questions

- Which regimes are available for each financial year, and who publishes their slabs?
- Can employees elect a regime, and when does that election lock for a tax year?
- Which deductions, exemptions, and proof documents apply to each regime?
- Can employees switch regimes during the year, and how should prior TDS be reconciled?
- Should the payroll system compare both regimes and recommend one, or only calculate the employee's election?
- How should employer-paid benefits and mid-year hires affect annual projections?

The current sample payroll selects the `NEW` regime. The versioned slab table stores a regime key, so adding an `OLD` regime does not require changing the slab-calculation algorithm; employee elections and regime-specific deductions still need product rules and data fields.

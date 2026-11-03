# Phase 3, Day 11: Vendor bills and spending controls

## Workflow

`POST /expenses` records a bill as `SUBMITTED`. A reviewer uses `POST /expenses/{expense_id}/approve`; the submitter cannot approve their own bill. Approval posts the bill once to the ledger. `POST /expenses/{expense_id}/pay` accepts only an approved bill and posts a separate payment entry.

The bill entry debits the bill's expense category and input GST (when applicable), then credits Accounts Payable (`2001`). The payment entry debits Accounts Payable and credits the selected bank or cash account. The payment therefore clears the liability without recording the expense a second time.

Historical `UNPAID` rows in `expenses.csv` load as `APPROVED`; `PAID` rows remain `PAID`. Imported rows retain their source ledger entry IDs and approval identities, including legacy records where the submitter and approver match. The separation of duties check applies to approvals made through the new workflow.

## Spending reports and duplicate review

- `GET /expenses/vendor-spend` returns monthly totals by vendor, split into expense, GST, and gross bill totals.
- `GET /expenses/monthly-comparison` compares monthly gross totals in `expenses.csv` with the loaded bill records and returns the difference and a match flag.
- `GET /expenses/duplicates` finds same-vendor bills with a normalized matching reference, or bills with the same normalized description and total within three days.

The duplicate check is a review queue: it flags candidates for a person to inspect and does not reject bills based on approximate matches. The database also prevents reuse of the same exact bill reference for one vendor.

## CSV reconciliation

Run `scripts/load_all.py` to load the supplied source files, then call `/expenses/monthly-comparison`. The comparison uses gross bill totals (amount plus GST), since that is the total represented by each expense row in the source file. The report preserves month-by-month differences instead of hiding them in an overall total.

## API examples

```json
{
  "expense_date": "2026-10-01",
  "vendor_id": "V-001",
  "bill_reference": "BILL-2026-1042",
  "description": "Office rent",
  "department_id": "D09",
  "amount_excl_gst": "100000.00",
  "gst_rate_percent": "18.00",
  "submitted_by": "EMP-0100"
}
```

```json
{"approved_by": "EMP-0121"}
```

```json
{"paid_date": "2026-10-15", "payment_mode": "NEFT"}
```

Phase 2 Day 10: Clients, Invoices and Payments
==============================================

What the feature does
---------------------

LedgerForge stores clients, invoice headers, invoice items, and customer payments. An invoice starts as a draft. Sending it posts the sale to the same double-entry ledger used for payroll. Payments reduce the open receivable balance and are posted to that ledger too.

The API is available in Swagger at `http://127.0.0.1:8000/docs` under the `invoicing` tag.

Invoice statuses
----------------

| Status | Meaning |
|---|---|
| `DRAFT` | Prepared but not sent; it has no ledger posting. |
| `SENT` | Sent and posted, with no payment recorded and before its due date. |
| `PART_PAID` | Some money has been received and a balance remains. |
| `PAID` | The full invoice balance has been received. |
| `OVERDUE` | The due date has passed and a balance remains. |
| `CANCELLED` | A draft was cancelled, or an unpaid sent invoice was reversed. |

`as_of=YYYY-MM-DD` can be passed to list and detail actions so overdue status can be calculated for a chosen date. Draft and cancelled statuses remain unchanged.

GST and ledger rules
--------------------

Money is stored and calculated with `Decimal`, rounded to two decimal places. If GST is omitted, domestic clients default to 18% and international clients default to 0%. The API accepts an explicit GST percentage when a different rate applies.

| Event | Debit | Credit |
|---|---|---|
| Send invoice | Accounts receivable `1100`, invoice total | Service income `4001`–`4004`, subtotal; GST payable `2200`, tax |
| Receive payment | Bank `1001` (or cash `1002`), payment amount | Accounts receivable `1100`, payment amount |
| Cancel an unpaid sent invoice | Reversal of every original line | Reversal of every original line |

Draft invoices are never posted. Cancelling an unpaid sent invoice creates a reversing entry so the original remains auditable. An invoice that already has payments cannot be cancelled by this endpoint; it needs a credit note and refund workflow so the payment trail is not lost.

Example API flow
----------------

Create a client:

```bash
curl -X POST http://127.0.0.1:8000/clients \
  -H 'Content-Type: application/json' \
  -d '{"client_name":"Northstar Labs","country":"IN","client_type":"DOMESTIC","primary_service_line":"4001","payment_terms_days":30}'
```

Use the returned `client_id` to create an invoice:

```bash
curl -X POST http://127.0.0.1:8000/invoices \
  -H 'Content-Type: application/json' \
  -d '{"client_id":"CLIENT_ID_FROM_RESPONSE","invoice_date":"2026-10-01","items":[{"description":"Software services","quantity":"2","unit_price":"1000.00"}]}'
```

Send it, then record a payment using the invoice ID returned above:

```bash
curl -X POST 'http://127.0.0.1:8000/invoices/INVOICE_ID/send?as_of=2026-10-30'

curl -X POST 'http://127.0.0.1:8000/invoices/INVOICE_ID/payments?as_of=2026-10-30' \
  -H 'Content-Type: application/json' \
  -d '{"payment_date":"2026-10-20","amount":"1000.00","payment_mode":"NEFT","reference_no":"UTR-123"}'
```

View balances by client with `GET /receivables?as_of=2026-10-30`.

Load and reconcile the supplied records
---------------------------------------

The loader reads the four invoice CSVs from `03_Data/csv` when present:

```bash
python -m scripts.load_all
```

Post their history into the Task 9 ledger and run Check 3:

```bash
python verify_ledgerforge.py invoices \
  --data 03_Data/csv \
  --db 03_Data/phase2_day9_ledger_run.db \
  --export 03_Data/your_export \
  --as-of 2026-09-30 \
  --receivables-output reports/phase2_day10_receivables.csv
```

Check 3 verifies that draft and cancelled invoices are excluded, every eligible invoice has a ledger entry, and the balance in ledger account `1100` equals the open invoice balances.

**Recorded result**

```text
Posted sales invoices: 738 of 743
Posted customer payments: 709 of 709
Check 3 - Draft/cancelled invoices excluded: PASS
Check 3 - Every eligible invoice posted: PASS
Check 3 - Receivable account 1100: 139394278.00
Check 3 - Open invoice balances: 139394278.00
Check 3 - Ledger receivable equals open invoices: PASS
```

The complete client-level list is in `reports/phase2_day10_receivables.csv`.

Automated checks
----------------

Run the focused tests with:

```bash
pytest -q tests/test_invoices.py
```

The tests cover GST calculation and posting, one-time send behavior, partial and full payments, overpayment refusal, overdue status, international zero-GST default, draft cancellation, reversal of an unpaid sent invoice, and receivables for three clients.

# Phase 2 — Core Development

Phase 2 adds attendance and leave, payroll calculations, payslips, invoices, receivables, and the accounting ledger. The implementation extends the integrated application in the repository root.

## Implementation

- Attendance and time tracking: [`app/services/time_service.py`](../app/services/time_service.py), [`app/routers/time_tracking.py`](../app/routers/time_tracking.py)
- Payroll calculations and payslips: [`app/services/payroll_engine.py`](../app/services/payroll_engine.py), [`app/services/payslip_service.py`](../app/services/payslip_service.py), [`app/routers/payslips.py`](../app/routers/payslips.py)
- Invoices and accounting: [`app/services/invoice_service.py`](../app/services/invoice_service.py), [`app/routers/invoices.py`](../app/routers/invoices.py), [`scripts/`](../scripts/)
- Phase 2 migrations: [`alembic/versions/8a16c7430d2e_phase2_time_tracking.py`](../alembic/versions/8a16c7430d2e_phase2_time_tracking.py), [`alembic/versions/5a9f2b71c4d8_phase2_invoicing.py`](../alembic/versions/5a9f2b71c4d8_phase2_invoicing.py)

## Documentation and evidence

- [Phase 2 Day 6 report](../docs/phase2_day6_report.md)
- [Payroll calculation rules](../docs/phase2_day7_rules.md) and [mismatch log](../docs/phase2_day7_mismatch_log.md)
- [Payslips](../docs/phase2_day8_payslips.md) and [sample payslip](../reports/phase2_day8_sample_payslip.pdf)
- [Invoice and receivables implementation](../docs/phase2_day10_invoices.md) and [receivables report](../reports/phase2_day10_receivables.csv)
- [Phase 2 report](../output/pdf/Python_Nayan_Bharodiya_Phase2_Report.pdf)

# Phase 3 — Connected System

Phase 3 connects vendor expenses and payroll runs to the books, adds authentication and configurable tax rules, and produces financial reports. The implementation extends the integrated application in the repository root.

## Implementation

- Vendor expenses and payroll posting: [`app/services/expense_service.py`](../app/services/expense_service.py), [`app/services/payroll_batch.py`](../app/services/payroll_batch.py)
- Authentication and roles: [`app/security.py`](../app/security.py), [`app/routers/auth.py`](../app/routers/auth.py)
- Tax and financial reports: [`app/services/tax_rules.py`](../app/services/tax_rules.py), [`app/services/financial_reports.py`](../app/services/financial_reports.py), [`app/routers/financial_reports.py`](../app/routers/financial_reports.py)
- Phase 3 migrations: [`alembic/versions/9c2d41a7e6b1_phase3_vendor_expenses.py`](../alembic/versions/9c2d41a7e6b1_phase3_vendor_expenses.py), [`alembic/versions/61b4f2d9a0c3_phase3_payroll_runs.py`](../alembic/versions/61b4f2d9a0c3_phase3_payroll_runs.py), [`alembic/versions/3d8f7c2a91b4_auth_users.py`](../alembic/versions/3d8f7c2a91b4_auth_users.py), [`alembic/versions/4fb2a65c18d7_tax_rule_versions.py`](../alembic/versions/4fb2a65c18d7_tax_rule_versions.py)

## Documentation and evidence

- [Expenses](../docs/phase3_day11_expenses.md)
- [Payroll runs and books](../docs/phase3_day12_payroll.md) and [payroll reconciliation](../reports/phase3_day12_payroll_check2.csv)
- [Authentication and roles](../docs/task13_auth_roles.md)
- [Tax and statutory reports](../docs/task14_tax_and_statutory.md)
- [Financial reports](../docs/task15_financial_reports.md), [trial balance](../reports/task15_trial_balance.csv), and [report preview](../reports/task15_financial_reports.png)
- [Phase 3 report](../Python_Nayan_Bharodiya_Phase3_Report.pdf)

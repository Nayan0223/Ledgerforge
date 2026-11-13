# Phase 1 — Foundation

Phase 1 establishes the LedgerForge data model, employee and salary APIs, and initial database. The implementation is part of the integrated application in the repository root.

## Implementation

- Application setup and configuration: [`app/main.py`](../app/main.py), [`app/config.py`](../app/config.py), [`app/database.py`](../app/database.py)
- Core models and employee, department, and salary APIs: [`app/models.py`](../app/models.py), [`app/routers/`](../app/routers/), [`app/services/employee_service.py`](../app/services/employee_service.py), [`app/services/salary_service.py`](../app/services/salary_service.py)
- Initial database migration: [`alembic/versions/dfdf63f603f6_initial_schema.py`](../alembic/versions/dfdf63f603f6_initial_schema.py)
- Foundation data: [`data/csv/`](../data/csv/)

## Documentation and evidence

- [Phase 1 report](../docs/Python_Nayan_Bharodiya_Phase1_Report.pdf)
- [Entity relationship diagram](../docs/ER_DIAGRAM.md)
- [Project setup and run instructions](../README.md)

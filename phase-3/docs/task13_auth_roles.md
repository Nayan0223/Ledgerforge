# Task 13: Authentication and role access

`/auth/login` accepts a username and password and returns a signed HS256 JWT with a 30 minute expiry. Every other API route, including `/health`, requires a bearer token. The server looks up the user on every request and checks the current `is_active` and `role` values, so deactivation or a role change takes effect immediately.

Passwords are persisted as bcrypt hashes. The implementation SHA-256 prehashes the UTF-8 password before bcrypt to avoid bcrypt's 72-byte input limit. Set `SECRET_KEY` in the environment before serving the API; authentication returns 503 when it is missing. Never use an empty or example secret for deployment.

## Role table

| Route group | Admin | HR | Employee |
| --- | --- | --- | --- |
| `POST /auth/login` | Login | Login | Login |
| `GET /health`, `/departments` | Read | Read | Read |
| `GET /employees` and employee team | Read all | Read all | 403 |
| `GET /employees/{id}` | Any employee | Any employee | Own record only |
| Employee create/update | Create/update | Create/update | 403 |
| Employee soft delete | Allowed | 403 | 403 |
| `GET /employees/{id}/salary` and revisions | Any employee | Any employee | Own record only |
| Salary revision writes | Allowed | Allowed | 403 |
| Payslip JSON/PDF | Any employee | Any employee | Own employee ID only |
| Time and leave self-service routes | Any employee | Any employee | Own employee ID only |
| Shift and leave type reads | Allowed | Allowed | Shift list: 403; leave types: allowed |
| Shift writes / leave type writes | Allowed | 403 for shifts; allowed for leave types | 403 |
| Leave request decisions | Allowed | Allowed | 403 |
| Invoices, expenses, payroll runs | Allowed | Allowed | 403 |

## Local demo accounts

Run `python -m scripts.load_all` to load data and create demo accounts. The loader hashes these demo passwords before writing any user row:

| Role | Username | Demo password |
| --- | --- | --- |
| Admin | `admin@zenithnova.com` | `AdminPass123!` |
| HR | `hr@zenithnova.com` | `HrPass123!` |
| Employee | `employee@zenithnova.com` | `EmployeePass123!` |

These fixed credentials are for local learning only. Change or remove them before exposing the service.

## Security test results

`pytest -q tests/test_auth.py`: **13 passed**. The tests cover five unauthenticated routes returning 401, five employee wrong-role checks returning 403, hashed passwords, 30 minute expiry metadata, employee ID substitution on employee and payslip reads, and immediate token rejection after deactivation.

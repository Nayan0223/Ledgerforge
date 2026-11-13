Phase 2, Day 8: Payslips
========================

The API calculates the figures with the Task 7 engine and returns them as JSON or as a one-page PDF. The PDF puts net pay at the top, shows earnings and deductions in separate columns, and formats amounts with Indian digit grouping.

Local setup
-----------

The payroll CSVs are provided separately from the tracked project files. Set `PAYROLL_DATA_DIR` in the local `.env` file to the folder containing `payroll_runs.csv`, `employees.csv`, `attendance.csv`, `employee_assignments.csv`, `salary_structures.csv`, `statutory_rates.csv`, `tax_slabs.csv`, `tax_parameters.csv`, and `performance_reviews.csv`. The default is `03_Data/csv`.

Keep `.env` local. `.gitignore` already excludes it. `.env.example` contains only configuration placeholders.

Endpoints
---------

- `GET /payslips/{employee_id}/{run_id}` returns the payslip figures as JSON.
- `GET /payslips/{employee_id}/{run_id}/pdf` returns the PDF.

Both endpoints require an HS256 signed bearer token with `sub`, `role`, and `exp` claims. An employee can access their own payslip. An `HR` or `human_resources` role can access any employee's payslip. Other signed users receive HTTP 403, and missing or invalid tokens receive HTTP 401.

For local Swagger testing, create a short-lived employee token with `python -m scripts.make_payslip_token EMP-0011`, then paste the printed token into Swagger's Authorize box. Swagger adds the `Bearer` prefix. Use `python -m scripts.make_payslip_token EMP-0001 --role HR` for an HR test token. Tokens expire after 15 minutes by default and can be limited to 1–60 minutes. The token utility is for local practice; a deployed system should validate tokens from the company's identity provider.

PDF checks
----------

The sample PDF is `reports/phase2_day8_sample_payslip.pdf`. It is calculated for EMP-0011 in payroll run PR-2025-04. The service calculates the full monthly payroll set each time it builds a payslip, so it uses the same calculation path as the Task 7 batch output.

Three generated PDFs were compared with their matching rows in `payroll_items.csv`:

| Employee | Payroll run | Gross pay | Total deductions | Net pay |
| --- | --- | ---: | ---: | ---: |
| EMP-0006 | PR-2025-04 | 4,79,009.00 | 1,13,100.81 | 3,65,908.19 |
| EMP-0011 | PR-2025-04 | 36,969.21 | 1,334.69 | 35,634.52 |
| EMP-0294 | PR-2025-04 | 19,949.10 | 1,063.30 | 18,885.80 |

The three selected rows match exactly. Task 7's overall payroll comparison remains below its 99% goal because the source files omit some bonus approvals, deduction details, and employee tax withholding inputs. The payslip figures still come from the engine; the answer key is read only by the comparison test.

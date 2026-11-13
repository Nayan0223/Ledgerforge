Entity-Relationship (ER) Architecture & Data Model
==================================================

Mermaid ER Diagram
------------------

```mermaid
erDiagram
    departments ||--o{ employees : "employs"
    departments ||--o{ employee_assignments : "assigned_to"
    roles ||--o{ employees : "defines_role"
    roles ||--o{ employee_assignments : "assigned_role"
    employees ||--o{ employees : "manages (manager_id)"
    employees ||--o{ employee_assignments : "has_history"
    employees ||--o{ salary_revisions : "receives"
    employees ||--o{ salary_structures : "has_components"
    salary_components ||--o{ salary_structures : "component_type"
    salary_revisions ||--o{ salary_structures : "instantiates"

    departments {
        string department_id PK "e.g. D01"
        string department_name "Engineering, HR, etc."
        string cost_center "CC-ENG, CC-HR"
        string description "Nullable"
    }

    roles {
        string role_id PK "e.g. R01"
        string role_title "Software Engineer, etc."
        string job_family "Software Engineering"
        int level "1 to 7"
        string overtime_eligible "Y/N"
        decimal min_annual_ctc "INR CTC band lower bound"
        decimal max_annual_ctc "INR CTC band upper bound"
        string description "Nullable"
        string is_billable "Y/N"
        string grade "A1, B1, etc."
    }

    employees {
        string employee_id PK "EMP0001"
        string full_name "Full legal name"
        string first_name "Given name"
        string last_name "Family name"
        string work_email UK "Unique company email"
        string personal_email "Nullable personal contact"
        string phone "Nullable contact number"
        date date_of_birth "Nullable for privacy"
        string gender "Nullable"
        string department_id FK "departments.department_id"
        string role_id FK "roles.role_id"
        string manager_id FK "employees.employee_id (self-referential, Nullable for CEO)"
        date hire_date "Date joined company"
        date exit_date "Nullable until employee departs"
        string employment_status "ACTIVE, RESIGNED, TERMINATED"
        string employment_type "PERMANENT, CONTRACT"
        string work_location "City / Site"
        string work_mode "HYBRID, ONSITE, REMOTE"
        string city "City"
        string state "State"
        string pf_applicable "Y/N"
        string esi_applicable "Y/N"
        string overtime_eligible "Y/N"
        boolean is_active "True if currently employed"
        datetime created_at "Audit timestamp"
        datetime updated_at "Audit timestamp"
    }

    employee_assignments {
        string assignment_id PK "ASG00001"
        string employee_id FK "employees.employee_id"
        string department_id FK "departments.department_id"
        string role_id FK "roles.role_id"
        string manager_id FK "employees.employee_id (Nullable)"
        date effective_from "Start date of assignment"
        date effective_to "Nullable if currently active assignment"
        string reason "INITIAL_HIRE, TRANSFER, PROMOTION"
        string notes "Nullable assignment notes"
    }

    salary_components {
        string component_id PK "SC01"
        string component_code UK "BASIC, HRA, SPECIAL, PF_EMP"
        string component_name "Basic Salary, House Rent Allowance"
        string component_type "EARNING or DEDUCTION"
        string is_taxable "Y/N"
        int display_order "Order in payslip"
    }

    salary_revisions {
        string revision_id PK "REV00001"
        string employee_id FK "employees.employee_id"
        date effective_date "Date revision takes effect"
        decimal previous_gross "Nullable for initial hire"
        decimal new_gross "Monthly gross CTC"
        decimal percent_change "Nullable for initial hire"
        string reason "INITIAL_HIRE, ANNUAL_RAISE, PROMOTION"
        string approved_by "Manager / Exec who approved, Nullable"
        string notes "Nullable audit notes"
        datetime created_at "Audit timestamp"
    }

    salary_structures {
        string structure_id PK "SAL000001"
        string employee_id FK "employees.employee_id"
        string component_id FK "salary_components.component_id"
        string revision_id FK "salary_revisions.revision_id"
        decimal amount "Monthly INR amount"
        string currency "INR"
        date effective_from "Effective start date"
        date effective_to "Nullable if current revision"
        datetime created_at "Audit timestamp"
    }
```

---

1. Explanation of Nullable Columns
----------------------------------

1. **`employees.manager_id`**: The Chief Executive Officer (CEO) sits at the root of the corporate hierarchy and reports to no one, and new hires may briefly be unassigned during reorgs.
2. **`employees.exit_date` / `employee_assignments.effective_to` / `salary_structures.effective_to`**: Current active employees and open date-effective intervals have no end date; setting `NULL` signifies that the record represents the currently active state until a future terminating event occurs.
3. **`employees.date_of_birth` / `personal_email` / `phone` & `departments.description`**: Personal contact information is optional during initial onboarding and privacy intake, and text descriptions/notes provide optional context without blocking critical transactional workflows.

---

2. Why `employees.manager_id` points to `employees`
---------------------------------------------------

`employees.manager_id` represents an **Adjacency List Model** for self-referential hierarchical trees. Because every manager is first and foremost an employee with their own salary, department, employment status, and benefits, storing managers in the same `employees` table guarantees data integrity without duplicating employee schemas. An employee's direct reporting chain can be navigated with standard recursive queries or self-joins.

---

3. Answering: "Who was in department D05 on 30 June 2025?"
----------------------------------------------------------

Employees change departments over time due to transfers, promotions, and reorganizations. To answer point-in-time organizational queries accurately without overwriting history, we query the date-effective `employee_assignments` table:

```sql
SELECT
    e.employee_id,
    e.full_name,
    ea.role_id,
    ea.effective_from,
    ea.effective_to
FROM employee_assignments ea
JOIN employees e ON ea.employee_id = e.employee_id
WHERE ea.department_id = 'D05'
  AND ea.effective_from <= '2025-06-30'
  AND (ea.effective_to IS NULL OR ea.effective_to >= '2025-06-30');
```

**Why this works:**
- Any assignment that began on or before June 30, 2025 (`effective_from <= '2025-06-30'`) and either has no end date (`effective_to IS NULL`) or ended on/after June 30, 2025 (`effective_to >= '2025-06-30'`) was actively in force on that exact calendar day.
- This historical auditability is critical for payroll cost-center allocation, department headcounts, and tax compliance.

"""Generate all CSV data for Zenith Nova Technologies.
Run: python -m scripts.generate_data
"""
import csv
import os
import random
from datetime import date, timedelta
from decimal import Decimal

random.seed(42)  # Reproducible data

DATA_DIR = "data/csv"
os.makedirs(DATA_DIR, exist_ok=True)

# ── Helper data ──
FIRST_NAMES_M = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan",
    "Krishna", "Ishaan", "Shaurya", "Atharva", "Advik", "Pranav", "Advaith",
    "Dhruv", "Kabir", "Ritvik", "Aarush", "Kayaan", "Darsh", "Veer", "Sahil",
    "Rohan", "Rahul", "Amit", "Vikram", "Karan", "Nikhil", "Siddharth",
    "Anand", "Deepak", "Manish", "Rajesh", "Suresh", "Ganesh", "Harish",
    "Yash", "Dev", "Ravi", "Kunal", "Gaurav", "Tarun", "Vishal", "Akash",
    "Naveen", "Piyush", "Ashish", "Ajay", "Varun", "Neeraj", "Prateek",
    "Harsh", "Mohit", "Sumit", "Ankit", "Tushar", "Shivam", "Mayank", "Aryan",
    "Parth", "Jay", "Om", "Rudra", "Neil", "Samar", "Laksh", "Rehan",
    "Viraj", "Arnav", "Kartik", "Mihir", "Chirag", "Hemant", "Soham",
    "Tanmay", "Ishan", "Rishabh", "Abhinav", "Anirudh", "Madhav", "Raghav",
]
FIRST_NAMES_F = [
    "Aanya", "Diya", "Saanvi", "Ananya", "Aadhya", "Aaradhya", "Myra",
    "Isha", "Sara", "Anika", "Priya", "Neha", "Pooja", "Shreya", "Divya",
    "Kavya", "Riya", "Tanvi", "Nisha", "Meera", "Anjali", "Swati", "Pallavi",
    "Sonali", "Preeti", "Jyoti", "Gayatri", "Lakshmi", "Bhavna", "Sneha",
    "Rashmi", "Deepika", "Simran", "Ritika", "Sakshi", "Nikita", "Kiara",
    "Aisha", "Zara", "Mira", "Pari", "Tara", "Nandini", "Aditi", "Kriti",
    "Esha", "Navya", "Siya", "Avni", "Trisha", "Rhea", "Disha", "Mahira",
    "Anvi", "Ira", "Pihu", "Amaira", "Charvi", "Manasvi", "Samaira",
    "Vanya", "Ridhi", "Keya", "Miraya", "Shanaya", "Aradhana", "Janvi",
]
LAST_NAMES = [
    "Sharma", "Patel", "Kumar", "Singh", "Reddy", "Nair", "Iyer", "Menon",
    "Gupta", "Agarwal", "Joshi", "Rao", "Desai", "Shah", "Mehta", "Verma",
    "Chauhan", "Mishra", "Pandey", "Tiwari", "Saxena", "Kapoor", "Malhotra",
    "Bhatia", "Khanna", "Arora", "Bansal", "Jain", "Thakur", "Sinha",
    "Chaudhary", "Yadav", "Pillai", "Varma", "Das", "Mukherjee", "Bose",
    "Sen", "Chatterjee", "Ghosh", "Banerjee", "Roy", "Dutta", "Shetty",
    "Hegde", "Kulkarni", "Patil", "Pawar", "Deshpande", "Kamath",
    "Krishnamurthy", "Ramanathan", "Subramaniam", "Venkatesh", "Naidu",
    "Choudhury", "Bajaj", "Ahuja", "Sethi", "Grover", "Bhatt", "Trivedi",
    "Parikh", "Modi", "Gandhi", "Mistry", "Rajan", "Menon", "Nambiar",
    "George", "Thomas", "Joseph", "Abraham", "Philip", "John", "David",
]

LOCATIONS = [
    ("Bengaluru", "Karnataka", "HYBRID"),
    ("Bengaluru", "Karnataka", "ONSITE"),
    ("Bengaluru", "Karnataka", "REMOTE"),
    ("Mumbai", "Maharashtra", "HYBRID"),
    ("Mumbai", "Maharashtra", "ONSITE"),
    ("Hyderabad", "Telangana", "HYBRID"),
    ("Hyderabad", "Telangana", "ONSITE"),
    ("Delhi NCR", "Delhi", "HYBRID"),
    ("Pune", "Maharashtra", "HYBRID"),
    ("Chennai", "Tamil Nadu", "HYBRID"),
]

# Department -> role mapping
DEPT_ROLES = {
    "D01": ["R01", "R02", "R03", "R04", "R05", "R06", "R07", "R08"],
    "D02": ["R09", "R10", "R11", "R12"],
    "D03": ["R13", "R14", "R15", "R16", "R17", "R18"],
    "D04": ["R19", "R20", "R21", "R22"],
    "D05": ["R23", "R24", "R25", "R26", "R27"],
    "D06": ["R28", "R29", "R30", "R31", "R32", "R33"],
    "D07": ["R34", "R35", "R36", "R37", "R38"],
    "D08": ["R39", "R40", "R41", "R42", "R43"],
    "D09": ["R44", "R45", "R46", "R47", "R48"],
    "D10": ["R49", "R50", "R51", "R52"],
    "D11": ["R53", "R54", "R55", "R56", "R57"],
}

# Target sizes per department to reach 745 total
DEPT_SIZES = {
    "D01": 210,  # Engineering - biggest
    "D02": 45,
    "D03": 85,
    "D04": 60,
    "D05": 35,
    "D06": 40,
    "D07": 65,
    "D08": 50,
    "D09": 55,
    "D10": 25,
    "D11": 75,
}

# Role salary ranges (from roles.csv)
ROLE_SALARY = {}
with open(f"{DATA_DIR}/roles.csv") as f:
    reader = csv.DictReader(f)
    for row in reader:
        ROLE_SALARY[row["role_id"]] = (
            float(row["min_annual_ctc"]),
            float(row["max_annual_ctc"]),
        )


def random_date(start: date, end: date) -> date:
    delta = (end - start).days
    return start + timedelta(days=random.randint(0, max(delta, 0)))


def generate_email(first: str, last: str, used_emails: set) -> str:
    base = f"{first.lower()}.{last.lower()}@zenithnova.com"
    if base not in used_emails:
        used_emails.add(base)
        return base
    for i in range(1, 100):
        candidate = f"{first.lower()}.{last.lower()}{i}@zenithnova.com"
        if candidate not in used_emails:
            used_emails.add(candidate)
            return candidate
    return base


# ── Generate employees ──
employees = []
used_emails: set[str] = set()
emp_counter = 0

# CEO first
emp_counter += 1
eid = f"EMP{emp_counter:04d}"
ceo = {
    "employee_id": eid,
    "full_name": "Vikram Rajan",
    "first_name": "Vikram",
    "last_name": "Rajan",
    "work_email": "vikram.rajan@zenithnova.com",
    "personal_email": "vikram.rajan@gmail.com",
    "phone": "+91-9876543210",
    "date_of_birth": "1975-03-15",
    "gender": "M",
    "department_id": "D01",
    "role_id": "R58",  # CEO
    "manager_id": "",
    "hire_date": "2018-01-15",
    "exit_date": "",
    "employment_status": "ACTIVE",
    "employment_type": "PERMANENT",
    "work_location": "Bengaluru",
    "work_mode": "HYBRID",
    "city": "Bengaluru",
    "state": "Karnataka",
    "pf_applicable": "Y",
    "esi_applicable": "N",
    "overtime_eligible": "N",
    "is_active": "TRUE",
}
employees.append(ceo)
used_emails.add(ceo["work_email"])

# Department heads (managers)
dept_heads = {}
for dept_id in sorted(DEPT_ROLES.keys()):
    roles = DEPT_ROLES[dept_id]
    # Pick a senior role for the head
    head_role = roles[-1]  # last = most senior
    emp_counter += 1
    eid = f"EMP{emp_counter:04d}"
    gender = random.choice(["M", "F"])
    first = random.choice(FIRST_NAMES_M if gender == "M" else FIRST_NAMES_F)
    last = random.choice(LAST_NAMES)
    email = generate_email(first, last, used_emails)
    loc = random.choice(LOCATIONS[:3])  # HQ in Bengaluru
    hire = random_date(date(2018, 2, 1), date(2020, 12, 31))
    dob = random_date(date(1970, 1, 1), date(1985, 12, 31))

    emp = {
        "employee_id": eid,
        "full_name": f"{first} {last}",
        "first_name": first,
        "last_name": last,
        "work_email": email,
        "personal_email": f"{first.lower()}.{last.lower()}@gmail.com",
        "phone": f"+91-{random.randint(7000000000, 9999999999)}",
        "date_of_birth": dob.isoformat(),
        "gender": gender,
        "department_id": dept_id,
        "role_id": head_role,
        "manager_id": "EMP0001",  # CEO
        "hire_date": hire.isoformat(),
        "exit_date": "",
        "employment_status": "ACTIVE",
        "employment_type": "PERMANENT",
        "work_location": loc[0],
        "work_mode": loc[2],
        "city": loc[0],
        "state": loc[1],
        "pf_applicable": "Y",
        "esi_applicable": "N",
        "overtime_eligible": "N",
        "is_active": "TRUE",
    }
    employees.append(emp)
    dept_heads[dept_id] = eid

# Sub-managers per department
dept_sub_managers = {}
for dept_id in sorted(DEPT_ROLES.keys()):
    roles = DEPT_ROLES[dept_id]
    target = DEPT_SIZES[dept_id]
    # 1 sub-manager per 15 employees
    n_sub = max(1, target // 15)
    sub_roles = [r for r in roles if r not in [roles[-1]]]
    if not sub_roles:
        sub_roles = roles
    # Pick mid-senior roles
    mid_senior = sub_roles[len(sub_roles) // 2 :]
    if not mid_senior:
        mid_senior = sub_roles

    dept_sub_managers[dept_id] = []
    for _ in range(n_sub):
        emp_counter += 1
        eid = f"EMP{emp_counter:04d}"
        gender = random.choice(["M", "F"])
        first = random.choice(FIRST_NAMES_M if gender == "M" else FIRST_NAMES_F)
        last = random.choice(LAST_NAMES)
        email = generate_email(first, last, used_emails)
        loc = random.choice(LOCATIONS)
        hire = random_date(date(2019, 1, 1), date(2022, 6, 30))
        dob = random_date(date(1975, 1, 1), date(1990, 12, 31))
        role = random.choice(mid_senior)

        emp = {
            "employee_id": eid,
            "full_name": f"{first} {last}",
            "first_name": first,
            "last_name": last,
            "work_email": email,
            "personal_email": f"{first.lower()}.{last.lower()}@gmail.com",
            "phone": f"+91-{random.randint(7000000000, 9999999999)}",
            "date_of_birth": dob.isoformat(),
            "gender": gender,
            "department_id": dept_id,
            "role_id": role,
            "manager_id": dept_heads[dept_id],
            "hire_date": hire.isoformat(),
            "exit_date": "",
            "employment_status": "ACTIVE",
            "employment_type": "PERMANENT",
            "work_location": loc[0],
            "work_mode": loc[2],
            "city": loc[0],
            "state": loc[1],
            "pf_applicable": "Y",
            "esi_applicable": "N",
            "overtime_eligible": "N",
            "is_active": "TRUE",
        }
        employees.append(emp)
        dept_sub_managers[dept_id].append(eid)

# Regular employees
for dept_id in sorted(DEPT_ROLES.keys()):
    roles = DEPT_ROLES[dept_id]
    target = DEPT_SIZES[dept_id]
    current_in_dept = sum(1 for e in employees if e["department_id"] == dept_id)
    remaining = target - current_in_dept

    managers_pool = [dept_heads[dept_id]] + dept_sub_managers[dept_id]
    # Weight toward junior/mid roles
    junior_roles = roles[: max(len(roles) // 2, 2)]

    for _ in range(remaining):
        emp_counter += 1
        eid = f"EMP{emp_counter:04d}"
        gender = random.choice(["M", "F"])
        first = random.choice(FIRST_NAMES_M if gender == "M" else FIRST_NAMES_F)
        last = random.choice(LAST_NAMES)
        email = generate_email(first, last, used_emails)
        loc = random.choice(LOCATIONS)
        hire = random_date(date(2019, 6, 1), date(2026, 6, 30))
        dob = random_date(date(1980, 1, 1), date(2002, 12, 31))
        role = random.choice(junior_roles) if random.random() < 0.7 else random.choice(roles[:-1] if len(roles) > 1 else roles)
        manager = random.choice(managers_pool)

        # Some employees have left
        is_exited = random.random() < 0.05  # 5% attrition
        exit_dt = ""
        status = "ACTIVE"
        is_active = "TRUE"
        if is_exited and hire < date(2026, 6, 1):
            exit_dt = random_date(
                max(hire + timedelta(days=90), date(2024, 1, 1)), date(2026, 8, 31)
            ).isoformat()
            status = "RESIGNED"
            is_active = "FALSE"

        # Some contractors
        emp_type = "PERMANENT"
        if random.random() < 0.08:
            emp_type = "CONTRACT"

        ot = "N"
        # Check role OT eligibility
        for rd in ROLE_SALARY:
            if rd == role:
                break

        pf = "Y"
        esi = "N"
        # ESI applicable for lower salaries
        min_sal, _ = ROLE_SALARY.get(role, (500000, 1000000))
        if min_sal < 500000:
            esi = random.choice(["Y", "N"])

        emp = {
            "employee_id": eid,
            "full_name": f"{first} {last}",
            "first_name": first,
            "last_name": last,
            "work_email": email,
            "personal_email": f"{first.lower()}.{last.lower()}@gmail.com"
            if random.random() > 0.3
            else "",
            "phone": f"+91-{random.randint(7000000000, 9999999999)}"
            if random.random() > 0.1
            else "",
            "date_of_birth": dob.isoformat(),
            "gender": gender,
            "department_id": dept_id,
            "role_id": role,
            "manager_id": manager,
            "hire_date": hire.isoformat(),
            "exit_date": exit_dt,
            "employment_status": status,
            "employment_type": emp_type,
            "work_location": loc[0],
            "work_mode": loc[2],
            "city": loc[0],
            "state": loc[1],
            "pf_applicable": pf,
            "esi_applicable": esi,
            "overtime_eligible": ot,
            "is_active": is_active,
        }
        employees.append(emp)

print(f"employees.csv: {len(employees)} rows")

# Write employees
with open(f"{DATA_DIR}/employees.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(employees[0].keys()))
    w.writeheader()
    w.writerows(employees)

# ── Employee assignments ──
assignments = []
assign_counter = 0
for emp in employees:
    assign_counter += 1
    aid = f"ASG{assign_counter:05d}"
    assignments.append(
        {
            "assignment_id": aid,
            "employee_id": emp["employee_id"],
            "department_id": emp["department_id"],
            "role_id": emp["role_id"],
            "manager_id": emp["manager_id"],
            "effective_from": emp["hire_date"],
            "effective_to": emp["exit_date"] if emp["exit_date"] else "",
            "reason": "INITIAL_HIRE",
            "notes": "",
        }
    )
    # Some employees transferred departments
    if random.random() < 0.06 and emp["employment_status"] == "ACTIVE":
        new_dept = random.choice([d for d in DEPT_ROLES if d != emp["department_id"]])
        new_role = random.choice(DEPT_ROLES[new_dept][:3])  # junior roles
        transfer_date = random_date(
            date.fromisoformat(emp["hire_date"]) + timedelta(days=365),
            date(2026, 6, 30),
        )
        # Close old assignment
        assignments[-1]["effective_to"] = (
            transfer_date - timedelta(days=1)
        ).isoformat()

        assign_counter += 1
        aid = f"ASG{assign_counter:05d}"
        assignments.append(
            {
                "assignment_id": aid,
                "employee_id": emp["employee_id"],
                "department_id": new_dept,
                "role_id": new_role,
                "manager_id": dept_heads[new_dept],
                "effective_from": transfer_date.isoformat(),
                "effective_to": "",
                "reason": "TRANSFER",
                "notes": f"Transferred from {emp['department_id']} to {new_dept}",
            }
        )

print(f"employee_assignments.csv: {len(assignments)} rows")
with open(f"{DATA_DIR}/employee_assignments.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(assignments[0].keys()))
    w.writeheader()
    w.writerows(assignments)

# ── Salary components ──
components = [
    ("SC01", "BASIC", "Basic Salary", "EARNING", "Y", 1),
    ("SC02", "HRA", "House Rent Allowance", "EARNING", "Y", 2),
    ("SC03", "CONV", "Conveyance Allowance", "EARNING", "N", 3),
    ("SC04", "MEDICAL", "Medical Allowance", "EARNING", "N", 4),
    ("SC05", "SPECIAL", "Special Allowance", "EARNING", "Y", 5),
    ("SC06", "LTA", "Leave Travel Allowance", "EARNING", "N", 6),
    ("SC07", "PF_EMP", "PF Employee Contribution", "DEDUCTION", "N", 7),
    ("SC08", "PF_ER", "PF Employer Contribution", "DEDUCTION", "N", 8),
    ("SC09", "PT", "Professional Tax", "DEDUCTION", "N", 9),
    ("SC10", "BONUS", "Performance Bonus", "EARNING", "Y", 10),
]

with open(f"{DATA_DIR}/salary_components.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(
        [
            "component_id",
            "component_code",
            "component_name",
            "component_type",
            "is_taxable",
            "display_order",
        ]
    )
    for c in components:
        w.writerow(c)
print(f"salary_components.csv: {len(components)} rows")

# ── Salary structures and revisions ──
structures = []
revisions = []
struct_counter = 0
rev_counter = 0

for emp in employees:
    eid = emp["employee_id"]
    role = emp["role_id"]
    hire = date.fromisoformat(emp["hire_date"])

    min_ctc, max_ctc = ROLE_SALARY.get(role, (500000, 1000000))
    # Pick a salary within range (monthly)
    annual = round(random.uniform(min_ctc, max_ctc), 2)
    monthly_gross = round(Decimal(str(annual)) / 12, 2)

    # Initial revision
    rev_counter += 1
    rid = f"REV{rev_counter:05d}"
    revisions.append(
        {
            "revision_id": rid,
            "employee_id": eid,
            "effective_date": hire.isoformat(),
            "previous_gross": "",
            "new_gross": str(monthly_gross),
            "percent_change": "",
            "reason": "INITIAL_HIRE",
            "approved_by": emp["manager_id"],
            "notes": "Initial salary at joining",
        }
    )

    # Break into components
    basic = round(monthly_gross * Decimal("0.40"), 2)
    hra = round(monthly_gross * Decimal("0.20"), 2)
    conv = Decimal("1600.00")
    medical = Decimal("1250.00")
    lta = round(monthly_gross * Decimal("0.05"), 2)
    special = monthly_gross - basic - hra - conv - medical - lta
    if special < 0:
        special = Decimal("0")
        # Adjust basic to balance
        basic = monthly_gross - hra - conv - medical - lta
        if basic < 0:
            basic = monthly_gross * Decimal("0.50")
            hra = monthly_gross * Decimal("0.25")
            conv = Decimal("0")
            medical = Decimal("0")
            lta = Decimal("0")
            special = monthly_gross - basic - hra

    comp_amounts = {
        "SC01": basic,
        "SC02": hra,
        "SC03": conv,
        "SC04": medical,
        "SC05": special,
        "SC06": lta,
    }

    # Determine effective_to for initial structure (might be replaced by raise)
    # Check if employee gets a raise
    has_raise = (
        emp["employment_status"] == "ACTIVE"
        and hire < date(2026, 1, 1)
        and random.random() < 0.35
    )
    raise_date = None
    if has_raise:
        # Annual raise in January or April
        raise_month = random.choice([1, 4])
        raise_year = random.choice([2025, 2026])
        raise_date = date(raise_year, raise_month, 1)
        if raise_date <= hire:
            raise_date = date(hire.year + 1, raise_month, 1)
        if raise_date > date(2026, 9, 30):
            has_raise = False
            raise_date = None

    eff_to_initial = (raise_date - timedelta(days=1)).isoformat() if raise_date else ""

    for comp_id, amt in comp_amounts.items():
        struct_counter += 1
        sid = f"SAL{struct_counter:06d}"
        structures.append(
            {
                "structure_id": sid,
                "employee_id": eid,
                "component_id": comp_id,
                "revision_id": rid,
                "amount": str(round(amt, 2)),
                "currency": "INR",
                "effective_from": hire.isoformat(),
                "effective_to": eff_to_initial,
            }
        )

    # Raise revision
    if has_raise and raise_date:
        pct_increase = round(Decimal(str(random.uniform(5, 25))), 4)
        new_monthly = round(monthly_gross * (1 + pct_increase / 100), 2)

        rev_counter += 1
        rid2 = f"REV{rev_counter:05d}"
        revisions.append(
            {
                "revision_id": rid2,
                "employee_id": eid,
                "effective_date": raise_date.isoformat(),
                "previous_gross": str(monthly_gross),
                "new_gross": str(new_monthly),
                "percent_change": str(pct_increase),
                "reason": "ANNUAL_RAISE",
                "approved_by": emp["manager_id"],
                "notes": f"Annual performance-based raise ({pct_increase}%)",
            }
        )

        # New component breakdown
        basic2 = round(new_monthly * Decimal("0.40"), 2)
        hra2 = round(new_monthly * Decimal("0.20"), 2)
        conv2 = Decimal("1600.00")
        medical2 = Decimal("1250.00")
        lta2 = round(new_monthly * Decimal("0.05"), 2)
        special2 = new_monthly - basic2 - hra2 - conv2 - medical2 - lta2
        if special2 < 0:
            special2 = Decimal("0")
            basic2 = new_monthly - hra2 - conv2 - medical2 - lta2

        comp_amounts2 = {
            "SC01": basic2,
            "SC02": hra2,
            "SC03": conv2,
            "SC04": medical2,
            "SC05": special2,
            "SC06": lta2,
        }

        for comp_id, amt in comp_amounts2.items():
            struct_counter += 1
            sid = f"SAL{struct_counter:06d}"
            structures.append(
                {
                    "structure_id": sid,
                    "employee_id": eid,
                    "component_id": comp_id,
                    "revision_id": rid2,
                    "amount": str(round(amt, 2)),
                    "currency": "INR",
                    "effective_from": raise_date.isoformat(),
                    "effective_to": "",
                }
            )

print(f"salary_revisions.csv: {len(revisions)} rows")
print(f"salary_structures.csv: {len(structures)} rows")

with open(f"{DATA_DIR}/salary_revisions.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(revisions[0].keys()))
    w.writeheader()
    w.writerows(revisions)

with open(f"{DATA_DIR}/salary_structures.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(structures[0].keys()))
    w.writeheader()
    w.writerows(structures)

print("\n✅ All CSV files generated successfully!")
print(f"   departments.csv:          11 rows")
print(f"   roles.csv:                58 rows")
print(f"   employees.csv:            {len(employees)} rows")
print(f"   employee_assignments.csv: {len(assignments)} rows")
print(f"   salary_components.csv:    {len(components)} rows")
print(f"   salary_revisions.csv:     {len(revisions)} rows")
print(f"   salary_structures.csv:    {len(structures)} rows")

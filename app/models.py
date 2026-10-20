"""SQLAlchemy models for the Zenith Nova organisation and salary history."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Index, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class Department(Base):
    __tablename__ = "departments"

    department_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    department_name: Mapped[str] = mapped_column(String(100), nullable=False)
    cost_center: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[str | None] = mapped_column(String(300), nullable=True)

    employees: Mapped[list["Employee"]] = relationship(back_populates="department")


class Role(Base):
    __tablename__ = "roles"

    role_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    role_title: Mapped[str] = mapped_column(String(120), nullable=False)
    job_family: Mapped[str] = mapped_column(String(80), nullable=False)
    level: Mapped[int] = mapped_column(nullable=False)
    overtime_eligible: Mapped[str] = mapped_column(String(1), nullable=False, default="N")
    min_annual_ctc: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    max_annual_ctc: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    description: Mapped[str | None] = mapped_column(String(300), nullable=True)
    is_billable: Mapped[str] = mapped_column(String(1), nullable=False, default="N")
    grade: Mapped[str] = mapped_column(String(20), nullable=False)


class Employee(Base):
    __tablename__ = "employees"
    __table_args__ = (
        Index("ix_employees_department_id", "department_id"),
        Index("ix_employees_manager_id", "manager_id"),
        Index("ix_employees_full_name", "full_name"),
        Index("ix_employees_employment_status", "employment_status"),
        Index("ix_employees_role_id", "role_id"),
    )

    employee_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    first_name: Mapped[str] = mapped_column(String(80), nullable=False)
    last_name: Mapped[str] = mapped_column(String(80), nullable=False)
    work_email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    personal_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(20), nullable=True)
    department_id: Mapped[str] = mapped_column(
        ForeignKey("departments.department_id"), nullable=False
    )
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.role_id"), nullable=False)
    manager_id: Mapped[str | None] = mapped_column(
        ForeignKey("employees.employee_id"), nullable=True
    )
    hire_date: Mapped[date] = mapped_column(Date, nullable=False)
    exit_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    employment_status: Mapped[str] = mapped_column(String(20), nullable=False)
    employment_type: Mapped[str] = mapped_column(String(20), nullable=False, default="PERMANENT")
    work_location: Mapped[str] = mapped_column(String(80), nullable=False)
    work_mode: Mapped[str] = mapped_column(String(20), nullable=False)
    city: Mapped[str] = mapped_column(String(80), nullable=False)
    state: Mapped[str] = mapped_column(String(80), nullable=False)
    pf_applicable: Mapped[str] = mapped_column(String(1), nullable=False, default="Y")
    esi_applicable: Mapped[str] = mapped_column(String(1), nullable=False, default="N")
    overtime_eligible: Mapped[str] = mapped_column(String(1), nullable=False, default="N")
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    department: Mapped["Department"] = relationship(back_populates="employees")
    role: Mapped["Role"] = relationship()
    manager: Mapped["Employee | None"] = relationship(
        back_populates="reports", remote_side="Employee.employee_id"
    )
    reports: Mapped[list["Employee"]] = relationship(back_populates="manager")
    assignments: Mapped[list["EmployeeAssignment"]] = relationship(
        back_populates="employee", foreign_keys="[EmployeeAssignment.employee_id]"
    )
    salary_structures: Mapped[list["SalaryStructure"]] = relationship(
        back_populates="employee"
    )
    salary_revisions: Mapped[list["SalaryRevision"]] = relationship(
        back_populates="employee"
    )


class EmployeeAssignment(Base):
    __tablename__ = "employee_assignments"
    __table_args__ = (
        Index("ix_assignments_employee_id", "employee_id"),
        Index("ix_assignments_department_id", "department_id"),
        Index("ix_assignments_dates", "employee_id", "effective_from"),
    )

    assignment_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    employee_id: Mapped[str] = mapped_column(
        ForeignKey("employees.employee_id"), nullable=False
    )
    department_id: Mapped[str] = mapped_column(
        ForeignKey("departments.department_id"), nullable=False
    )
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.role_id"), nullable=False)
    manager_id: Mapped[str | None] = mapped_column(
        ForeignKey("employees.employee_id"), nullable=True
    )
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    reason: Mapped[str] = mapped_column(String(80), nullable=False)
    notes: Mapped[str | None] = mapped_column(String(300), nullable=True)

    employee: Mapped["Employee"] = relationship(
        back_populates="assignments", foreign_keys=[employee_id]
    )


class SalaryComponent(Base):
    __tablename__ = "salary_components"

    component_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    component_code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    component_name: Mapped[str] = mapped_column(String(100), nullable=False)
    component_type: Mapped[str] = mapped_column(String(20), nullable=False)
    is_taxable: Mapped[str] = mapped_column(String(1), nullable=False, default="Y")
    display_order: Mapped[int] = mapped_column(nullable=False)


class SalaryRevision(Base):
    __tablename__ = "salary_revisions"
    __table_args__ = (Index("ix_revisions_employee_id", "employee_id"),)

    revision_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    employee_id: Mapped[str] = mapped_column(
        ForeignKey("employees.employee_id"), nullable=False
    )
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    previous_gross: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    new_gross: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    percent_change: Mapped[Decimal | None] = mapped_column(Numeric(8, 4), nullable=True)
    reason: Mapped[str] = mapped_column(String(80), nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(16), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    employee: Mapped["Employee"] = relationship(back_populates="salary_revisions")
    structures: Mapped[list["SalaryStructure"]] = relationship(
        back_populates="revision"
    )


class SalaryStructure(Base):
    __tablename__ = "salary_structures"
    __table_args__ = (
        Index("ix_structures_employee_dates", "employee_id", "effective_from"),
        Index("ix_structures_component_id", "component_id"),
    )

    structure_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    employee_id: Mapped[str] = mapped_column(
        ForeignKey("employees.employee_id"), nullable=False
    )
    component_id: Mapped[str] = mapped_column(
        ForeignKey("salary_components.component_id"), nullable=False
    )
    revision_id: Mapped[str] = mapped_column(
        ForeignKey("salary_revisions.revision_id"), nullable=False
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )

    employee: Mapped["Employee"] = relationship(back_populates="salary_structures")
    component: Mapped["SalaryComponent"] = relationship()
    revision: Mapped["SalaryRevision"] = relationship(back_populates="structures")
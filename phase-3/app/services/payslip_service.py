from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from fastapi import HTTPException, status

from app.config import settings
from app.services.payroll_batch import calculate_rows


def get_payslip(employee_id: str, run_id: str) -> dict:
    data_dir = Path(settings.payroll_data_dir)
    try:
        rows = calculate_rows(data_dir)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Payroll source files are not available",
        ) from exc

    row = next((item for item in rows if item["employee_id"] == employee_id and item["run_id"] == run_id), None)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payslip not found")

    return payslip_from_row(row)


def payslip_from_row(row: dict[str, str]) -> dict:
    amount = lambda key: Decimal(row[key])
    return {
        "run_id": row["run_id"],
        "employee_id": row["employee_id"],
        "employee_name": row["employee_name"],
        "period_start": row["period_start"],
        "period_end": row["period_end"],
        "earnings": {
            "Basic": amount("basic"),
            "House rent allowance": amount("hra"),
            "Conveyance": amount("conveyance"),
            "Medical allowance": amount("medical"),
            "Special allowance": amount("special_allowance"),
            "Overtime": amount("overtime_pay"),
            "Variable pay": amount("variable_pay"),
        },
        "deductions": {
            "Employee PF": amount("pf_employee"),
            "Employee ESI": amount("esi_employee"),
            "Professional tax": amount("professional_tax"),
            "TDS": amount("tds"),
            "Other deductions": amount("other_deductions"),
        },
        "gross_pay": amount("gross_pay"),
        "total_deductions": amount("total_deductions"),
        "net_pay": amount("net_pay"),
    }


def format_indian_amount(amount: Decimal) -> str:
    value = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = "-" if value < 0 else ""
    whole, fraction = f"{abs(value):.2f}".split(".")
    if len(whole) > 3:
        tail = whole[-3:]
        head = whole[:-3]
        groups = []
        while head:
            groups.insert(0, head[-2:])
            head = head[:-2]
        whole = ",".join(groups + [tail])
    return f"{sign}{whole}.{fraction}"


def create_payslip_pdf(payslip: dict) -> bytes:
    lines = []

    def text(x: int, y: int, value: str, size: int = 10, bold: bool = False) -> None:
        encoded = value.encode("cp1252", "replace").decode("cp1252")
        escaped = encoded.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        face = "F2" if bold else "F1"
        lines.append(f"BT /{face} {size} Tf 1 0 0 1 {x} {y} Tm ({escaped}) Tj ET")

    def rule(y: int) -> None:
        lines.append(f"0.75 w 45 {y} m 550 {y} l S")

    text(45, 795, "ZENITH NOVA TECHNOLOGIES", 17, True)
    text(45, 772, "PAYSLIP", 12, True)
    text(45, 748, f"Pay period: {payslip['period_start']} to {payslip['period_end']}")
    text(45, 728, f"Employee: {payslip['employee_name']}")
    text(45, 710, f"Employee ID: {payslip['employee_id']}")
    text(45, 692, f"Payroll run: {payslip['run_id']}")
    rule(676)
    lines.append("0.94 g 45 615 505 43 re f 0 g")
    text(60, 641, "NET PAY", 11, True)
    text(365, 632, f"INR {format_indian_amount(payslip['net_pay'])}", 19, True)
    text(45, 590, "EARNINGS", 11, True)
    text(340, 590, "DEDUCTIONS", 11, True)
    text(45, 573, "Description")
    text(245, 573, "Amount (INR)")
    text(340, 573, "Description")
    text(470, 573, "Amount (INR)")
    rule(562)

    earnings = list(payslip["earnings"].items())
    deductions = list(payslip["deductions"].items())
    for index in range(max(len(earnings), len(deductions))):
        y = 543 - index * 24
        if index < len(earnings):
            name, amount = earnings[index]
            text(45, y, name)
            text(245, y, format_indian_amount(amount))
        if index < len(deductions):
            name, amount = deductions[index]
            text(340, y, name)
            text(470, y, format_indian_amount(amount))

    bottom = 543 - max(len(earnings), len(deductions)) * 24 - 10
    rule(bottom)
    text(45, bottom - 23, "Gross pay", 10, True)
    text(245, bottom - 23, f"INR {format_indian_amount(payslip['gross_pay'])}", 10, True)
    text(340, bottom - 23, "Total deductions", 10, True)
    text(470, bottom - 23, format_indian_amount(payslip["total_deductions"]), 10, True)
    lines.append("0.94 g 45 70 505 37 re f 0 g")
    text(60, 83, "NET PAY", 12, True)
    text(365, 82, f"INR {format_indian_amount(payslip['net_pay'])}", 15, True)
    text(45, 45, "Confidential payroll information. Share only with the employee or authorized HR.", 8)

    content = "\n".join(lines).encode("cp1252", "replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R /F2 6 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    ]
    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode())
        pdf.extend(body)
        pdf.extend(b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010} 00000 n \n".encode())
    pdf.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode())
    return bytes(pdf)

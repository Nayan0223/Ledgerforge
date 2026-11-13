import argparse
from pathlib import Path

from app.services.payslip_service import create_payslip_pdf, get_payslip


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("employee_id", nargs="?", default="EMP-0011")
    parser.add_argument("run_id", nargs="?", default="PR-2025-04")
    parser.add_argument("--output", type=Path, default=Path("reports/phase2_day8_sample_payslip.pdf"))
    arguments = parser.parse_args()
    payslip = get_payslip(arguments.employee_id, arguments.run_id)
    pdf = create_payslip_pdf(payslip)
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_bytes(pdf)
    print(f"Wrote {arguments.output}")


if __name__ == "__main__":
    main()

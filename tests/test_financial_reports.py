from decimal import Decimal

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)
REPORT_START = "2025-02-03"
REPORT_END = "2026-09-30"


def test_trial_balance_matches_official_ledger_without_group_accounts():
    response = client.get(
        f"/api/v1/financial-reports/trial-balance?start_date={REPORT_START}&end_date={REPORT_END}"
    )
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["totals"]["mismatches"] == 0
    assert Decimal(report["totals"]["period_debits"]) == Decimal(report["totals"]["period_credits"])
    assert Decimal(report["totals"]["closing_debit_balance"]) == Decimal(report["totals"]["closing_credit_balance"])
    assert report["accounts"]
    assert all(not account["is_group"] for account in report["accounts"])


def test_profit_and_loss_reproduces_official_headline_totals_and_group_rollups():
    response = client.get(
        f"/api/v1/financial-reports/profit-and-loss?start_date={REPORT_START}&end_date={REPORT_END}"
    )
    assert response.status_code == 200, response.text
    report = response.json()
    assert Decimal(report["revenue"]) == Decimal("1356523700.00")
    assert Decimal(report["expenses"]) == Decimal("831353931.29")
    assert Decimal(report["net_profit"]) == Decimal("525169768.71")
    groups = {row["account_code"]: Decimal(row["balance"]) for row in report["group_totals"]}
    assert groups["4000"] == Decimal(report["revenue"])
    assert groups["5000"] == Decimal(report["expenses"])


def test_balance_sheet_matches_official_totals_and_balances():
    response = client.get("/api/v1/financial-reports/balance-sheet?as_of=2026-09-30")
    assert response.status_code == 200, response.text
    report = response.json()
    assert Decimal(report["total_assets"]) == Decimal("874074145.58")
    assert Decimal(report["total_liabilities"]) == Decimal("348904376.87")
    assert Decimal(report["total_equity"]) == Decimal("0.00")
    assert Decimal(report["current_profit"]) == Decimal("525169768.71")
    assert Decimal(report["total_assets"]) == (
        Decimal(report["total_liabilities"])
        + Decimal(report["total_equity"])
        + Decimal(report["current_profit"])
    )
    assert report["difference"] == "0.00"
    assert report["balanced"] is True


def test_employee_cannot_read_financial_reports():
    login = client.post("/api/v1/auth/login", json={
        "username": "employee@zenithnova.com",
        "password": "EmployeePass123!",
    })
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    response = client.get(
        f"/api/v1/financial-reports/trial-balance?start_date={REPORT_START}&end_date={REPORT_END}",
        headers=headers,
    )
    assert response.status_code == 403

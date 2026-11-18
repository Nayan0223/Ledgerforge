import sqlite3
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote


CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def money(value: Decimal | str | int) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def connect_ledger(db_path: str | Path) -> sqlite3.Connection:
    path = Path(db_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Ledger database not found: {path}")
    uri = f"file:{quote(path.as_posix(), safe='/')}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def _normalize_account_code(value: str | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if text.endswith(".0"):
        text = text[:-2]
    return text


def _load_chart(connection: sqlite3.Connection) -> tuple[dict[str, dict], dict[str, dict]]:
    rows = connection.execute(
        "SELECT account_code, account_name, account_type, normal_balance, parent_code, is_group, is_active "
        "FROM chart_of_accounts ORDER BY account_code"
    ).fetchall()
    if not rows:
        raise ValueError("The ledger chart of accounts is empty")
    accounts = {}
    groups = {}
    for row in rows:
        account = {
            "account_code": str(row["account_code"]),
            "account_name": row["account_name"],
            "account_type": row["account_type"].upper(),
            "normal_balance": row["normal_balance"].upper(),
            "parent_code": _normalize_account_code(row["parent_code"]),
            "is_group": str(row["is_group"]).upper() == "Y",
            "is_active": str(row["is_active"]).upper() == "Y",
        }
        (groups if account["is_group"] else accounts)[account["account_code"]] = account
    return accounts, groups


def _activity(
    connection: sqlite3.Connection,
    end_date: date,
    start_date: date | None = None,
) -> dict[str, dict[str, Decimal]]:
    activity = defaultdict(lambda: {
        "opening_debits": ZERO,
        "opening_credits": ZERO,
        "period_debits": ZERO,
        "period_credits": ZERO,
        "closing_debits": ZERO,
        "closing_credits": ZERO,
    })
    rows = connection.execute(
        "SELECT l.account_code, l.debit, l.credit, e.entry_date "
        "FROM journal_lines l JOIN journal_entries e ON e.entry_id = l.entry_id "
        "WHERE e.status = 'POSTED' AND e.entry_date <= ? ORDER BY e.entry_date, e.entry_id, l.line_no",
        (end_date.isoformat(),),
    )
    for row in rows:
        account_code = str(row["account_code"])
        debit = Decimal(str(row["debit"] or "0"))
        credit = Decimal(str(row["credit"] or "0"))
        activity[account_code]["closing_debits"] += debit
        activity[account_code]["closing_credits"] += credit
        if start_date is not None and row["entry_date"] < start_date.isoformat():
            activity[account_code]["opening_debits"] += debit
            activity[account_code]["opening_credits"] += credit
        else:
            activity[account_code]["period_debits"] += debit
            activity[account_code]["period_credits"] += credit
    return activity


def _signed_normal_balance(debits: Decimal, credits: Decimal, normal_balance: str) -> Decimal:
    return money(debits - credits if normal_balance == "DEBIT" else credits - debits)


def trial_balance(db_path: str | Path, start_date: date, end_date: date) -> dict:
    if start_date > end_date:
        raise ValueError("start_date must be on or before end_date")
    path = Path(db_path).resolve()
    stat = path.stat()
    return _cached_trial_balance(str(path), stat.st_mtime_ns, stat.st_size, start_date, end_date)


@lru_cache(maxsize=64)
def _cached_trial_balance(
    db_path: str,
    modified_ns: int,
    size_bytes: int,
    start_date: date,
    end_date: date,
) -> dict:
    # The file fingerprint invalidates cached results after any ledger write.
    del modified_ns, size_bytes
    with connect_ledger(db_path) as connection:
        accounts, _ = _load_chart(connection)
        activity = _activity(connection, end_date, start_date)

    rows = []
    period_debits = period_credits = ZERO
    opening_debit_balance = opening_credit_balance = ZERO
    closing_debit_balance = closing_credit_balance = ZERO
    for code, account in accounts.items():
        values = activity[code]
        opening = _signed_normal_balance(values["opening_debits"], values["opening_credits"], account["normal_balance"])
        closing = _signed_normal_balance(values["closing_debits"], values["closing_credits"], account["normal_balance"])
        if account["normal_balance"] == "DEBIT":
            opening_debit, opening_credit = max(opening, ZERO), max(-opening, ZERO)
            closing_debit, closing_credit = max(closing, ZERO), max(-closing, ZERO)
        else:
            opening_debit, opening_credit = max(-opening, ZERO), max(opening, ZERO)
            closing_debit, closing_credit = max(-closing, ZERO), max(closing, ZERO)
        debits = money(values["period_debits"])
        credits = money(values["period_credits"])
        period_debits += debits
        period_credits += credits
        opening_debit_balance += opening_debit
        opening_credit_balance += opening_credit
        closing_debit_balance += closing_debit
        closing_credit_balance += closing_credit
        rows.append({
            **account,
            "opening_debit_balance": money(opening_debit),
            "opening_credit_balance": money(opening_credit),
            "period_debits": debits,
            "period_credits": credits,
            "closing_debit_balance": money(closing_debit),
            "closing_credit_balance": money(closing_credit),
        })
    rows.sort(key=lambda row: row["account_code"])
    return {
        "start_date": start_date,
        "end_date": end_date,
        "accounts": rows,
        "totals": {
            "opening_debit_balance": money(opening_debit_balance),
            "opening_credit_balance": money(opening_credit_balance),
            "period_debits": money(period_debits),
            "period_credits": money(period_credits),
            "closing_debit_balance": money(closing_debit_balance),
            "closing_credit_balance": money(closing_credit_balance),
            "mismatches": int(money(period_debits) != money(period_credits) or money(closing_debit_balance) != money(closing_credit_balance)),
        },
    }


def _account_statement_rows(accounts: dict[str, dict], activity: dict, account_type: str) -> list[dict]:
    rows = []
    for code, account in accounts.items():
        if account["account_type"] != account_type:
            continue
        values = activity[code]
        if account["normal_balance"] == "DEBIT":
            balance = values["period_debits"] - values["period_credits"]
        else:
            balance = values["period_credits"] - values["period_debits"]
        rows.append({
            "account_code": code,
            "account_name": account["account_name"],
            "parent_code": account["parent_code"],
            "balance": money(balance),
        })
    return sorted(rows, key=lambda row: row["account_code"])


def _group_totals(
    groups: dict[str, dict],
    accounts: dict[str, dict],
    balances: dict[str, Decimal],
    account_types: set[str] | None = None,
) -> list[dict]:
    if account_types is not None:
        groups = {code: group for code, group in groups.items() if group["account_type"] in account_types}
    totals = defaultdict(lambda: ZERO)
    for code, account in accounts.items():
        parent_code = account["parent_code"]
        if parent_code in groups:
            totals[parent_code] += balances.get(code, ZERO)
    return [
        {
            "account_code": code,
            "account_name": group["account_name"],
            "balance": money(totals[code]),
        }
        for code, group in sorted(groups.items())
    ]


def profit_and_loss(db_path: str | Path, start_date: date, end_date: date) -> dict:
    if start_date > end_date:
        raise ValueError("start_date must be on or before end_date")
    with connect_ledger(db_path) as connection:
        accounts, groups = _load_chart(connection)
        activity = _activity(connection, end_date, start_date)
    income_rows = _account_statement_rows(accounts, activity, "INCOME")
    expense_rows = _account_statement_rows(accounts, activity, "EXPENSE")
    revenue = money(sum((row["balance"] for row in income_rows), ZERO))
    expenses = money(sum((row["balance"] for row in expense_rows), ZERO))
    group_balances = {row["account_code"]: row["balance"] for row in income_rows + expense_rows}
    # Group rows are presentation-only rollups. Report totals use leaf rows once.
    group_rows = _group_totals(groups, accounts, group_balances, {"INCOME", "EXPENSE"})
    return {
        "start_date": start_date,
        "end_date": end_date,
        "revenue": revenue,
        "expenses": expenses,
        "net_profit": money(revenue - expenses),
        "income_accounts": income_rows,
        "expense_accounts": expense_rows,
        "group_totals": group_rows,
    }


def balance_sheet(db_path: str | Path, as_of: date) -> dict:
    with connect_ledger(db_path) as connection:
        accounts, groups = _load_chart(connection)
        activity = _activity(connection, as_of)
    details = {"ASSET": [], "LIABILITY": [], "EQUITY": []}
    category_totals = {"ASSET": ZERO, "LIABILITY": ZERO, "EQUITY": ZERO}
    statement_balances = {}
    for code, account in accounts.items():
        account_type = account["account_type"]
        if account_type not in details:
            continue
        values = activity[code]
        if account_type == "ASSET":
            balance = values["closing_debits"] - values["closing_credits"]
        else:
            balance = values["closing_credits"] - values["closing_debits"]
        balance = money(balance)
        category_totals[account_type] += balance
        statement_balances[code] = balance
        details[account_type].append({
            "account_code": code,
            "account_name": account["account_name"],
            "parent_code": account["parent_code"],
            "balance": balance,
        })
    # Since this ledger has not posted closing entries, current profit includes
    # all posted P&L activity since the ledger's first entry.
    earnings = profit_and_loss(db_path, date.min, as_of)
    current_profit = earnings["net_profit"]
    total_assets = money(category_totals["ASSET"])
    total_liabilities = money(category_totals["LIABILITY"])
    total_equity = money(category_totals["EQUITY"])
    rhs = money(total_liabilities + total_equity + current_profit)
    group_rows = _group_totals(groups, accounts, statement_balances, {"ASSET", "LIABILITY", "EQUITY"})
    return {
        "as_of": as_of,
        "assets": sorted(details["ASSET"], key=lambda row: row["account_code"]),
        "liabilities": sorted(details["LIABILITY"], key=lambda row: row["account_code"]),
        "equity": sorted(details["EQUITY"], key=lambda row: row["account_code"]),
        "group_totals": group_rows,
        "total_assets": total_assets,
        "total_liabilities": total_liabilities,
        "total_equity": total_equity,
        "current_profit": current_profit,
        "liabilities_equity_and_profit": rhs,
        "difference": money(total_assets - rhs),
        "balanced": total_assets == rhs,
    }


def financial_summary(db_path: str | Path, as_of: date | None = None) -> dict:
    with connect_ledger(db_path) as connection:
        latest = connection.execute(
            "SELECT MAX(entry_date) FROM journal_entries WHERE status = 'POSTED'"
        ).fetchone()[0]
    if latest is None:
        raise ValueError("The ledger has no posted entries")
    as_of = as_of or date.fromisoformat(latest)
    pnl = profit_and_loss(db_path, date.min, as_of)
    sheet = balance_sheet(db_path, as_of)
    return {
        "as_of": as_of,
        "revenue": pnl["revenue"],
        "expenses": pnl["expenses"],
        "profit": pnl["net_profit"],
        "assets": sheet["total_assets"],
        "liabilities": sheet["total_liabilities"],
        "equity": sheet["total_equity"],
        "balance_difference": sheet["difference"],
        "balanced": sheet["balanced"],
    }

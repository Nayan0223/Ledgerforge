import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from app.config import settings
from app.schemas import BalanceSheetOut, ProfitAndLossOut, TrialBalanceOut
from app.security import Principal, require_roles
from app.services import financial_reports


router = APIRouter(prefix="/financial-reports", tags=["financial reports"])
report_access = Depends(require_roles("admin", "hr"))


def _read_report(callback, *args):
    try:
        return callback(settings.ledger_db_path, *args)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (FileNotFoundError, sqlite3.Error) as exc:
        raise HTTPException(status_code=503, detail="Ledger reports are unavailable") from exc


@router.get("/trial-balance", response_model=TrialBalanceOut)
def get_trial_balance(
    start_date: date = Query(...),
    end_date: date = Query(...),
    _principal: Principal = report_access,
):
    return _read_report(financial_reports.trial_balance, start_date, end_date)


@router.get("/profit-and-loss", response_model=ProfitAndLossOut)
def get_profit_and_loss(
    start_date: date = Query(...),
    end_date: date = Query(...),
    _principal: Principal = report_access,
):
    return _read_report(financial_reports.profit_and_loss, start_date, end_date)


@router.get("/balance-sheet", response_model=BalanceSheetOut)
def get_balance_sheet(
    as_of: date = Query(...),
    _principal: Principal = report_access,
):
    return _read_report(financial_reports.balance_sheet, as_of)

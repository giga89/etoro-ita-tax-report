"""Parser for the eToro Account Statement XLSX (annual)."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Iterator

import openpyxl

from ..model import (
    AccountSummary,
    Activity,
    ClosedPosition,
    D,
    Dataset,
    Dividend,
    FinancialSummaryRow,
    parse_dt,
)


def _rows(ws, start: int = 2) -> Iterator[tuple]:
    return ws.iter_rows(min_row=start, values_only=True)


def parse_xlsx(path: Path) -> Dataset:
    wb = openpyxl.load_workbook(path, data_only=True)

    account = _parse_account_summary(wb["Account Summary"])
    financial = _parse_financial_summary(wb["Financial Summary"])
    closed = _parse_closed_positions(wb["Closed Positions"])
    activities = _parse_activities(wb["Account Activity"])
    dividends = _parse_dividends(wb["Dividends"])

    return Dataset(
        account=account,
        financial_summary=financial,
        closed_positions=closed,
        activities=activities,
        dividends=dividends,
    )


def _parse_account_summary(ws) -> AccountSummary:
    raw: dict[str, tuple] = {}
    for row in ws.iter_rows(values_only=True):
        nz = [c for c in row if c not in (None, "")]
        if len(nz) >= 2 and isinstance(nz[0], str):
            raw[nz[0].strip()] = tuple(nz[1:])

    def cell(label: str, idx: int = 0):
        return raw.get(label, (None,))[idx] if raw.get(label) else None

    return AccountSummary(
        name=cell("Name") or "",
        username=cell("Username") or "",
        start=parse_dt(cell("Start Date")) ,
        end=parse_dt(cell("End Date")),
        beginning_realized_usd=D(cell("Beginning Realized Equity", 0)),
        beginning_realized_eur=D(cell("Beginning Realized Equity", 1)),
        deposits_usd=D(cell("Deposits", 0)),
        adjustments_usd=D(cell("Adjustments", 0)),
        adjustments_eur=D(cell("Adjustments", 1)),
        pnl_usd=D(cell("Profit or Loss (Closed positions only)", 0)),
        pnl_eur=D(cell("Profit or Loss (Closed positions only)", 1)),
        dividends_usd=D(cell("Dividends", 0)),
        dividends_eur=D(cell("Dividends", 1)),
        sdrt_usd=D(cell("SDRT Charge", 0)),
        sdrt_eur=D(cell("SDRT Charge", 1)),
        ending_realized_usd=D(cell("Ending Realized Equity", 0)),
        ending_realized_eur=D(cell("Ending Realized Equity", 1)),
        raw_rows=raw,
    )


def _parse_financial_summary(ws) -> list[FinancialSummaryRow]:
    out: list[FinancialSummaryRow] = []
    for row in _rows(ws):
        if not row or not row[0]:
            continue
        out.append(FinancialSummaryRow(
            name=str(row[0]),
            usd=D(row[1]),
            eur=D(row[2]),
            tax_rate=D(row[3]),
        ))
    return out


def _parse_closed_positions(ws) -> list[ClosedPosition]:
    out: list[ClosedPosition] = []
    for row in _rows(ws):
        if row[0] is None:
            continue
        out.append(ClosedPosition(
            position_id=str(row[0]),
            action=str(row[1]),
            long_short=str(row[2]),
            amount_usd=D(row[3]),
            units=D(row[4]),
            open_date=parse_dt(row[5]),
            close_date=parse_dt(row[6]),
            leverage=str(row[7]),
            spread_fees_usd=D(row[8]),
            market_spread_usd=D(row[9]),
            profit_usd=D(row[10]),
            profit_eur=D(row[11]),
            fx_open=D(row[12]),
            fx_close=D(row[13]),
            open_rate=D(row[14]),
            close_rate=D(row[15]),
            overnight_fees_div=D(row[18]) if row[18] not in (None, "-") else Decimal("0"),
            type=str(row[20]) if row[20] else "",
            isin=str(row[21]) if row[21] else None,
        ))
    return out


def _parse_activities(ws) -> list[Activity]:
    out: list[Activity] = []
    for row in _rows(ws):
        if row[0] is None:
            continue
        out.append(Activity(
            date=parse_dt(row[0]),
            type=str(row[1]) if row[1] else "",
            details=str(row[2]) if row[2] else "",
            amount_usd=D(row[3]),
            units=D(row[4]) if row[4] not in (None, "-") else Decimal("0"),
            realized_change_usd=D(row[5]),
            realized_equity_usd=D(row[6]),
            balance_usd=D(row[7]),
            position_id=str(row[8]) if row[8] and row[8] != "-" else None,
            asset_type=str(row[9]) if row[9] and row[9] != "-" else None,
            nwa=D(row[10]),
        ))
    return out


def _parse_dividends(ws) -> list[Dividend]:
    out: list[Dividend] = []
    for row in _rows(ws):
        if row[0] is None:
            continue
        rate_raw = str(row[8]).replace("%", "").strip() if row[8] else "0"
        out.append(Dividend(
            date=parse_dt(row[0]).date(),
            instrument=str(row[1]) if row[1] else "",
            net_div_usd=D(row[2]),
            currency=str(row[4]) if row[4] else "",
            franked=str(row[5]) if row[5] else "",
            franking_credits_aud=D(row[6]) if row[6] not in (None, "-") else Decimal("0"),
            net_div_eur=D(row[7]),
            wh_rate_pct=D(rate_raw),
            wh_usd=D(row[9]),
            wh_eur=D(row[10]),
            position_id=str(row[11]) if row[11] and row[11] != "-" else None,
            type=str(row[12]) if row[12] else "",
            isin=str(row[13]) if row[13] else None,
        ))
    return out

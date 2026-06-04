"""Domain model: typed records for trades, dividends, activities, etc."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Optional


def D(x) -> Decimal:
    """Robust Decimal conversion from str/int/float/None."""
    if x is None or x == "" or x == "-":
        return Decimal("0")
    if isinstance(x, Decimal):
        return x
    if isinstance(x, (int, float)):
        # Round through str to avoid binary noise.
        return Decimal(str(x))
    s = str(x).strip().replace("\u00a0", "").replace(" ", "")
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    # eToro uses "." as decimal separator in XLSX, but PDFs use ",".
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    elif "," in s and "." in s:
        # Thousand separator + decimal: assume "." thousands, "," decimals (IT style).
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    return Decimal(s)


def parse_dt(s) -> Optional[datetime]:
    if s is None or s == "" or s == "-":
        return None
    if isinstance(s, datetime):
        return s
    if isinstance(s, date):
        return datetime.combine(s, datetime.min.time())
    s = str(s).strip()
    for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ValueError(f"Unrecognised date: {s!r}")


@dataclass
class ClosedPosition:
    position_id: str
    action: str                 # instrument name as eToro renders it
    long_short: str
    amount_usd: Decimal
    units: Decimal
    open_date: datetime
    close_date: datetime
    leverage: str
    spread_fees_usd: Decimal
    market_spread_usd: Decimal
    profit_usd: Decimal
    profit_eur: Decimal
    fx_open: Decimal            # EUR per USD at open (from "FX rate at open (USD)")
    fx_close: Decimal
    open_rate: Decimal          # instrument price at open (instrument-ccy)
    close_rate: Decimal
    overnight_fees_div: Decimal
    type: str                   # Stocks | ETF | CFD | Crypto | ...
    isin: Optional[str]


@dataclass
class Activity:
    date: datetime
    type: str
    details: str
    amount_usd: Decimal
    units: Decimal
    realized_change_usd: Decimal
    realized_equity_usd: Decimal
    balance_usd: Decimal
    position_id: Optional[str]
    asset_type: Optional[str]
    nwa: Decimal


@dataclass
class Dividend:
    date: date
    instrument: str
    net_div_usd: Decimal
    currency: str
    franked: str
    franking_credits_aud: Decimal
    net_div_eur: Decimal
    wh_rate_pct: Decimal
    wh_usd: Decimal
    wh_eur: Decimal
    position_id: Optional[str]
    type: str                    # Stocks | ETF | CFD ...
    isin: Optional[str]


@dataclass
class AccountSummary:
    name: str
    username: str
    start: datetime
    end: datetime
    beginning_realized_usd: Decimal
    beginning_realized_eur: Decimal
    deposits_usd: Decimal
    adjustments_usd: Decimal
    adjustments_eur: Decimal
    pnl_usd: Decimal
    pnl_eur: Decimal
    dividends_usd: Decimal
    dividends_eur: Decimal
    sdrt_usd: Decimal
    sdrt_eur: Decimal
    ending_realized_usd: Decimal
    ending_realized_eur: Decimal
    raw_rows: dict = field(default_factory=dict)


@dataclass
class FinancialSummaryRow:
    name: str
    usd: Decimal
    eur: Decimal
    tax_rate: Decimal


@dataclass
class Dataset:
    account: AccountSummary
    financial_summary: list[FinancialSummaryRow]
    closed_positions: list[ClosedPosition]
    activities: list[Activity]
    dividends: list[Dividend]

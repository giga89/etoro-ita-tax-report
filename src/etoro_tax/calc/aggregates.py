"""Aggregations for the main 'Plusvalenze/Minusvalenze' tables and friends."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from ..classification import country_from_isin, etf_regime, is_italian_isin
from ..fx import usd_to_eur
from ..model import ClosedPosition, Dataset


Z = Decimal("0")


@dataclass
class AssetClassRow:
    label: str
    cost_eur: Decimal = Z
    proceeds_eur: Decimal = Z
    pnl_eur: Decimal = Z


@dataclass
class FinancialAggregates:
    rows: list[AssetClassRow] = field(default_factory=list)
    total_pnl_eur: Decimal = Z
    etf_arm_plus_eur: Decimal = Z   # plusvalenze ETF ARM -> RM31 (sostitutiva)
    crypto: AssetClassRow | None = None


def trade_cost_proceeds_eur(p: ClosedPosition) -> tuple[Decimal, Decimal]:
    """Cost (at open) and proceeds (at close) in EUR using ECB EUR/USD rates."""
    cost_eur = usd_to_eur(p.amount_usd, p.open_date)
    proceeds_eur = usd_to_eur(p.amount_usd + p.profit_usd, p.close_date)
    return cost_eur, proceeds_eur


def _bucket(p: ClosedPosition) -> str:
    t = (p.type or "").lower()
    if t == "stocks":
        return "Azione"
    if t == "crypto":
        return "Crypto"
    if t == "cfd":
        return "CFD"
    if t == "etf":
        regime = etf_regime(p.isin)
        return "ETF ARM" if regime in ("ARM", "ETC") else "ETF NON-ARM"
    return p.type or "Altro"


def financial_aggregates(ds: Dataset) -> FinancialAggregates:
    """Plus/Minus 26% breakdown by Tasse Trading asset-class bucket.

    ETF ARM split asymmetrically (Tasse Trading methodology):
      - per-trade positive PnL -> Quadro RM (imposta sostitutiva 26%)
      - per-trade negative PnL -> Quadro RT (compensable losses)
    """
    buckets: dict[str, AssetClassRow] = {}
    etf_arm_plus_total = Z

    for p in ds.closed_positions:
        cost, proceeds = trade_cost_proceeds_eur(p)
        pnl = proceeds - cost
        b = _bucket(p)

        if b == "ETF ARM" and pnl > 0:
            etf_arm_plus_total += pnl
            continue

        row = buckets.setdefault(b, AssetClassRow(label=b))
        row.cost_eur += cost
        row.proceeds_eur += proceeds
        row.pnl_eur += pnl

    crypto = buckets.pop("Crypto", None)

    stamp_eur = abs(ds.account.sdrt_eur)
    if stamp_eur != 0:
        buckets["Stamp duty"] = AssetClassRow(label="Stamp duty",
                                              cost_eur=stamp_eur,
                                              proceeds_eur=Z,
                                              pnl_eur=-stamp_eur)

    cfd_div_eur = Z
    for d in ds.dividends:
        if d.type.lower() == "cfd":
            cfd_div_eur += usd_to_eur(d.net_div_usd, d.date)
    if cfd_div_eur != 0:
        buckets["Pagamenti Sostitutivi Dividendi"] = AssetClassRow(
            label="Pagamenti Sostitutivi Dividendi",
            cost_eur=Z, proceeds_eur=cfd_div_eur, pnl_eur=cfd_div_eur,
        )

    ordered: list[AssetClassRow] = []
    for label in ("Azione", "CFD", "ETF ARM", "ETF NON-ARM",
                  "Pagamenti Sostitutivi Dividendi", "Stamp duty"):
        if label in buckets:
            ordered.append(buckets.pop(label))
    ordered.extend(buckets.values())

    total = sum((r.pnl_eur for r in ordered), Z)
    return FinancialAggregates(
        rows=ordered,
        total_pnl_eur=total,
        etf_arm_plus_eur=etf_arm_plus_total,
        crypto=crypto or AssetClassRow(label="Crypto"),
    )


# ---------------------------------------------------------------- dividends


@dataclass
class DividendRow:
    iso: str
    ade_code: str
    ade_name: str
    gross_eur: Decimal
    wh_eur: Decimal


@dataclass
class DividendBreakdown:
    italian_gross_eur: Decimal
    italian_wh_eur: Decimal
    stocks_by_country: list[DividendRow]
    etf_arm_by_country: list[DividendRow]
    etf_nonarm_by_country: list[DividendRow]


def _div_eur_at_ecb(d) -> tuple[Decimal, Decimal]:
    gross_usd = d.net_div_usd + d.wh_usd
    return usd_to_eur(gross_usd, d.date), usd_to_eur(d.wh_usd, d.date)


def dividend_breakdown(ds: Dataset) -> DividendBreakdown:
    italian_gross = Z
    italian_wh = Z
    stocks: dict[str, DividendRow] = {}
    etf_arm: dict[str, DividendRow] = {}
    etf_non: dict[str, DividendRow] = {}

    for d in ds.dividends:
        if d.type.lower() == "cfd":
            continue
        gross, wh = _div_eur_at_ecb(d)
        if is_italian_isin(d.isin):
            italian_gross += gross
            italian_wh += wh
            continue
        iso, code, name = country_from_isin(d.isin)
        if d.type.lower() in ("etf", "etfs"):
            regime = etf_regime(d.isin)
            target = etf_arm if regime in ("ARM", "ETC") else etf_non
        else:
            target = stocks
        row = target.setdefault(iso, DividendRow(iso=iso, ade_code=code, ade_name=name,
                                                  gross_eur=Z, wh_eur=Z))
        row.gross_eur += gross
        row.wh_eur += wh

    def srt(d: dict) -> list[DividendRow]:
        return sorted(d.values(), key=lambda r: r.iso)

    return DividendBreakdown(
        italian_gross_eur=italian_gross,
        italian_wh_eur=italian_wh,
        stocks_by_country=srt(stocks),
        etf_arm_by_country=srt(etf_arm),
        etf_nonarm_by_country=srt(etf_non),
    )


# ---------------------------------------------- activities: staking / interest


@dataclass
class ActivityRow:
    date: str
    kind: str
    asset: str
    amount_native: Decimal
    amount_eur: Decimal


@dataclass
class ActivityBuckets:
    staking: list[ActivityRow]
    bonus: list[ActivityRow]
    adjustments: list[ActivityRow]
    interest_pos_eur: Decimal
    interest_neg_eur: Decimal


def activity_breakdown(ds: Dataset) -> ActivityBuckets:
    staking: list[ActivityRow] = []
    bonus: list[ActivityRow] = []
    adjustments: list[ActivityRow] = []
    interest_pos = Z
    interest_neg = Z

    for a in ds.activities:
        eur = usd_to_eur(a.amount_usd, a.date)
        if a.type == "Staking":
            staking.append(ActivityRow(date=a.date.strftime("%Y-%m-%d"),
                                       kind=a.type, asset=a.details,
                                       amount_native=a.amount_usd, amount_eur=eur))
        elif a.type == "Adjustment":
            row = ActivityRow(date=a.date.strftime("%Y-%m-%d"),
                              kind=a.type, asset=a.details,
                              amount_native=a.amount_usd, amount_eur=eur)
            adjustments.append(row)
            if a.amount_usd > 0:
                bonus.append(row)
        elif a.type == "Interest Payment":
            if a.amount_usd >= 0:
                interest_pos += eur
            else:
                interest_neg += abs(eur)

    return ActivityBuckets(
        staking=staking,
        bonus=bonus,
        adjustments=adjustments,
        interest_pos_eur=interest_pos,
        interest_neg_eur=interest_neg,
    )

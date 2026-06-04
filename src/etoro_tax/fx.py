"""Daily ECB EUR/USD reference rates (and helpers for other currencies).

The static CSV ``ecb_usd_eur.csv`` is shipped with the package. For dates that
fall on weekends/holidays, the last available previous rate is used (BCE
convention). For currencies other than USD we fall back to a 1.0 EUR/EUR rate
or to a precomputed table per currency (TODO when needed).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from importlib import resources


@lru_cache(maxsize=1)
def _usd_table() -> dict[date, Decimal]:
    txt = resources.files("etoro_tax.data").joinpath("ecb_usd_eur.csv").read_text(encoding="utf-8")
    out: dict[date, Decimal] = {}
    for i, line in enumerate(txt.splitlines()):
        if i == 0 or not line.strip():
            continue
        d_str, v_str = line.split(",", 1)
        out[date.fromisoformat(d_str)] = Decimal(v_str)
    return out


def usd_per_eur(d: date | datetime) -> Decimal:
    """ECB reference rate USD per EUR for the given date (forward-fill on holidays)."""
    if isinstance(d, datetime):
        d = d.date()
    table = _usd_table()
    cur = d
    for _ in range(10):
        if cur in table:
            return table[cur]
        cur -= timedelta(days=1)
    raise KeyError(f"No ECB USD/EUR rate available within 10 days of {d}")


def usd_to_eur(amount_usd: Decimal, d: date | datetime) -> Decimal:
    """Convert a USD amount to EUR using the ECB rate of date d."""
    if amount_usd == 0:
        return Decimal("0")
    return amount_usd / usd_per_eur(d)

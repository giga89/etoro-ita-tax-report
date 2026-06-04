"""ETF classification + ISO country code lookup."""
from __future__ import annotations

from functools import lru_cache
from importlib import resources
from typing import Optional

import yaml


@lru_cache(maxsize=1)
def _etf_db() -> dict:
    txt = resources.files("etoro_tax.data").joinpath("etf_classification.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(txt).get("isins", {})


@lru_cache(maxsize=1)
def _country_db() -> dict:
    txt = resources.files("etoro_tax.data").joinpath("country_codes.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(txt)


def etf_regime(isin: Optional[str]) -> str:
    """Return ARM | NON_ARM | ETC | UNKNOWN."""
    if not isin:
        return "UNKNOWN"
    entry = _etf_db().get(isin)
    if entry:
        return entry.get("regime", "UNKNOWN")
    # Heuristic fallback: IE / LU / DE / FR domiciled UCITS are usually ARM.
    if isin[:2] in ("IE", "LU", "DE", "FR"):
        return "ARM"
    return "NON_ARM"


def country_from_isin(isin: Optional[str]) -> tuple[str, str, str]:
    """Return (iso2, ade_code, ade_name) for the country prefix of an ISIN."""
    db = _country_db()["country_codes"]
    if not isin or len(isin) < 2:
        return ("", "", "")
    iso = isin[:2]
    entry = db.get(iso)
    if entry:
        return (iso, entry["code"], entry["name"])
    return (iso, "", iso)


def is_italian_isin(isin: Optional[str]) -> bool:
    return bool(isin) and isin.startswith(_country_db().get("italian_isin_prefix", "IT"))

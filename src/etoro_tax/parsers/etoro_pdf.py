"""Parse totals from the eToro taxreport.pdf (compiled by eToro itself).

Used for cross-checking our computations. We don't aim to extract every
section: only the totals that map 1:1 to Tasse Trading's summary tables.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import pdfplumber

from ..model import D


@dataclass
class EtoroTaxTotals:
    rl2_total: Decimal | None = None         # Quadro RL totale
    rm31_ammontare_total: Decimal | None = None
    rm31_imposta_total: Decimal | None = None
    rt_corrispettivi_iia: Decimal | None = None    # SEZIONE II-A totale corrispettivi
    rt_plusminus_iia: Decimal | None = None        # RT52 plus/minus II-A
    rt_corrispettivi_iva: Decimal | None = None    # SEZIONE IV-A
    rt_plusminus_iva: Decimal | None = None        # RT56
    rt_corrispettivi_va: Decimal | None = None     # SEZIONE V-A 2025
    rt_plusminus_va: Decimal | None = None         # RT57
    raw_pages: list[str] = field(default_factory=list)


_TOTALS_PATTERNS = {
    "rl2_total": re.compile(r"Totale\s+RL2\s+([\d.,]+)", re.I),
    "rm31_pair": re.compile(r"Totale\s+RM31\s+([\d.,]+)\s+([\d.,]+)", re.I),
}


def parse_etoro_taxreport(path: Path, max_pages: int = 30) -> EtoroTaxTotals:
    """Read totals from the first ``max_pages`` pages of the eToro tax PDF."""
    totals = EtoroTaxTotals()
    with pdfplumber.open(path) as pdf:
        text_chunks: list[str] = []
        for page in pdf.pages[:max_pages]:
            t = page.extract_text() or ""
            text_chunks.append(t)
        totals.raw_pages = text_chunks
        full = "\n".join(text_chunks)

    if m := _TOTALS_PATTERNS["rl2_total"].search(full):
        totals.rl2_total = D(m.group(1))
    if m := _TOTALS_PATTERNS["rm31_pair"].search(full):
        totals.rm31_ammontare_total = D(m.group(1))
        totals.rm31_imposta_total = D(m.group(2))

    # RT sections: pick the totals next to known labels. The PDF layout puts
    # the value at the end of the line for SEZIONE labels.
    for line in full.splitlines():
        s = line.strip()
        if "SEZIONE II-A" in s and "Totale dei corrispettivi" in s:
            m = re.search(r"([\d.][\d.,]*)\s*$", s)
            if m and totals.rt_corrispettivi_iia is None:
                totals.rt_corrispettivi_iia = D(m.group(1))
        elif "SEZIONE IV-A" in s and "regime fiscale privilegiato" in s:
            m = re.search(r"([\d.][\d.,]*)\s*$", s)
            if m and totals.rt_corrispettivi_iva is None:
                totals.rt_corrispettivi_iva = D(m.group(1))
        elif "SEZIONE V-A" in s and "Totale dei corrispettivi" in s:
            m = re.search(r"([\d.][\d.,]*)\s*$", s)
            if m and totals.rt_corrispettivi_va is None:
                totals.rt_corrispettivi_va = D(m.group(1))
        elif "RT52" in s and "Sezione II-A" in s:
            m = re.search(r"(-?[\d.][\d.,]*)\s*$", s)
            if m and totals.rt_plusminus_iia is None:
                totals.rt_plusminus_iia = D(m.group(1))
        elif "RT56" in s and "Sezione IV-A" in s:
            m = re.search(r"(-?[\d.][\d.,]*)\s*$", s)
            if m and totals.rt_plusminus_iva is None:
                totals.rt_plusminus_iva = D(m.group(1))
        elif "RT57" in s and "Sezione V-A" in s:
            m = re.search(r"(-?[\d.][\d.,]*)\s*$", s)
            if m and totals.rt_plusminus_va is None:
                totals.rt_plusminus_va = D(m.group(1))

    return totals

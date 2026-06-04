"""Compare local computed totals against the eToro tax PDF."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from io import StringIO

from .calc.aggregates import FinancialAggregates
from .calc.quadri import Quadri
from .parsers.etoro_pdf import EtoroTaxTotals


@dataclass
class DiffRow:
    label: str
    local: Decimal | None
    etoro: Decimal | None

    @property
    def delta(self) -> Decimal | None:
        if self.local is None or self.etoro is None:
            return None
        return self.local - self.etoro


def build_diff(agg: FinancialAggregates, quadri: Quadri, etoro: EtoroTaxTotals) -> list[DiffRow]:
    by_section = {s.section: s for s in quadri.rt}
    local_rl = sum((r.reddito_eur for r in quadri.rl), Decimal(0))
    local_rm_amm = sum((r.ammontare_eur for r in quadri.rm), Decimal(0))
    local_rm_imp = sum((r.imposta_eur for r in quadri.rm), Decimal(0))

    return [
        DiffRow("Quadro RL totale", local_rl, etoro.rl2_total),
        DiffRow("Quadro RM31 ammontare", local_rm_amm, etoro.rm31_ammontare_total),
        DiffRow("Quadro RM31 imposta", local_rm_imp, etoro.rm31_imposta_total),
        DiffRow("RT Sez II-A corrispettivi",
                by_section.get("II-A").corrispettivi_eur if "II-A" in by_section else None,
                etoro.rt_corrispettivi_iia),
        DiffRow("RT Sez II-A plus/minus (RT52)",
                by_section.get("II-A").plus_minus_eur if "II-A" in by_section else None,
                etoro.rt_plusminus_iia),
        DiffRow("RT Sez V-A corrispettivi cripto",
                by_section.get("V-A").corrispettivi_eur if "V-A" in by_section else None,
                etoro.rt_corrispettivi_va),
        DiffRow("RT Sez V-A plus/minus cripto (RT57)",
                by_section.get("V-A").plus_minus_eur if "V-A" in by_section else None,
                etoro.rt_plusminus_va),
    ]


def render_diff_md(rows: list[DiffRow]) -> str:
    out = StringIO()
    out.write("# Diff calcoli locali vs eToro taxreport.pdf\n\n")
    out.write("| Voce | Calcolato | eToro PDF | Δ |\n|---|---:|---:|---:|\n")
    def f(x):
        return "" if x is None else f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    for r in rows:
        out.write(f"| {r.label} | {f(r.local)} | {f(r.etoro)} | {f(r.delta)} |\n")
    return out.getvalue()

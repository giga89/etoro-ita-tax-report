"""Render the human-readable Markdown report (Tasse Trading-style)."""
from __future__ import annotations

from decimal import Decimal
from io import StringIO

from .calc.aggregates import (
    ActivityBuckets,
    DividendBreakdown,
    FinancialAggregates,
)
from .calc.quadri import Quadri
from .model import Dataset


def _f(x: Decimal) -> str:
    if x is None:
        return ""
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def render_markdown(
    ds: Dataset,
    agg: FinancialAggregates,
    divs: DividendBreakdown,
    activities: ActivityBuckets,
    quadri: Quadri,
) -> str:
    out = StringIO()
    w = out.write
    a = ds.account

    w(f"# eToro — Report fiscale italiano {a.start.year}\n\n")
    w(f"- **Titolare**: {a.name}\n")
    w(f"- **Username**: {a.username}\n")
    w(f"- **Banca/Broker**: eToro (Europe) Ltd. — Cipro\n")
    w(f"- **Periodo**: {a.start.date()} → {a.end.date()}\n")
    w(f"- **Valuta conto**: USD\n\n")

    w("## Plus/Minus finanziarie (imposta sostitutiva 26%)\n\n")
    w("| Asset class | Costo EUR | Corrispettivo EUR | Plus/Minus EUR |\n")
    w("|---|---:|---:|---:|\n")
    for r in agg.rows:
        w(f"| {r.label} | {_f(r.cost_eur)} | {_f(r.proceeds_eur)} | {_f(r.pnl_eur)} |\n")
    w(f"| **Totale operazioni finanziarie** | | | **{_f(agg.total_pnl_eur)}** |\n\n")

    if agg.etf_arm_plus_eur > 0:
        w("### Plusvalenze ETF ARM (trasferite in Quadro RM, sostitutiva 26%)\n\n")
        w(f"- Plusvalenze ETF UCITS armonizzati distribuenti: **{_f(agg.etf_arm_plus_eur)} EUR**\n")
        w(f"- Imposta sostitutiva 26%: **{_f(agg.etf_arm_plus_eur * Decimal('0.26'))} EUR**\n\n")
        w("> Le minusvalenze ETF ARM restano nel Quadro RT (compensabili con altre plus).\n\n")

    if getattr(agg, "crypto", None):
        c = agg.crypto
        w("## Plus/Minus criptovalute\n\n")
        w("| Asset | Costo EUR | Corrispettivo EUR | Plus/Minus EUR |\n|---|---:|---:|---:|\n")
        w(f"| {c.label or 'Crypto'} | {_f(c.cost_eur)} | {_f(c.proceeds_eur)} | {_f(c.pnl_eur)} |\n\n")

    w("## Dividendi assoggettati a imposta redditi di capitale\n\n")
    w(f"_DIVIDENDI ITALIANI già soggetti a tassazione: EUR **{_f(divs.italian_gross_eur)}** "
      f"— Ritenuta: EUR **{_f(divs.italian_wh_eur)}**_\n\n")
    w("| Paese | Codice | Dividendo lordo EUR | Ritenuta EUR | Aliquota |\n|---|---|---:|---:|---:|\n")
    for r in divs.stocks_by_country:
        w(f"| {r.ade_name} | {r.iso} {r.ade_code} | {_f(r.gross_eur)} | {_f(-r.wh_eur)} | 26,0 |\n")
    tot_g = sum((r.gross_eur for r in divs.stocks_by_country), Decimal(0))
    tot_w = sum((r.wh_eur for r in divs.stocks_by_country), Decimal(0))
    w(f"| **Totale** | | **{_f(tot_g)}** | **{_f(-tot_w)}** | |\n\n")

    w("## Dividendi da posizioni in ETF\n\n")
    w("| Tipo | Paese | Codice | Lordo EUR | Ritenuta EUR | Aliquota |\n|---|---|---|---:|---:|---:|\n")
    for r in divs.etf_arm_by_country:
        w(f"| ETF ARM | {r.ade_name} | {r.iso} {r.ade_code} | {_f(r.gross_eur)} | {_f(-r.wh_eur)} | 26,0 |\n")
    for r in divs.etf_nonarm_by_country:
        w(f"| ETF NON-ARM | {r.ade_name} | {r.iso} {r.ade_code} | {_f(r.gross_eur)} | {_f(-r.wh_eur)} | 26,0 |\n")
    w("\n")

    w("## Staking, Bonus, Aggiustamenti\n\n")
    w("### Staking (Redditi)\n\n| Data | Tipo | EUR |\n|---|---|---:|\n")
    tot = Decimal(0)
    for r in activities.staking:
        w(f"| {r.date} | {r.kind} {r.asset} | {_f(r.amount_eur)} |\n")
        tot += r.amount_eur
    w(f"| | **Totale** | **{_f(tot)}** |\n\n")

    if activities.bonus:
        w("### Bonus / Compensi (Popular Investor / Refunds)\n\n| Data | Tipo | EUR |\n|---|---|---:|\n")
        totb = Decimal(0)
        for r in activities.bonus:
            w(f"| {r.date} | {r.kind} {r.asset} | {_f(r.amount_eur)} |\n")
            totb += r.amount_eur
        w(f"| | **Totale** | **{_f(totb)}** |\n\n")

    w("## Interessi\n\n")
    w(f"- Interessi attivi: **{_f(activities.interest_pos_eur)} EUR**\n")
    w(f"- Interessi passivi: **{_f(activities.interest_neg_eur)} EUR**\n\n")

    # ------------------------------------------------------------------
    # Compilazione 730 / Modello Redditi — mappa campo per campo
    # ------------------------------------------------------------------
    # Totali utili al 730/Redditi (gli stessi numeri già mostrati sopra)
    fin_corrispettivi = sum((r.proceeds_eur for r in agg.rows), Decimal(0))
    fin_costo = sum((r.cost_eur for r in agg.rows), Decimal(0))
    cry_corrispettivi = agg.crypto.proceeds_eur if getattr(agg, "crypto", None) else Decimal(0)
    cry_costo = agg.crypto.cost_eur if getattr(agg, "crypto", None) else Decimal(0)
    cry_pnl = agg.crypto.pnl_eur if getattr(agg, "crypto", None) else Decimal(0)
    etf_arm_plus = agg.etf_arm_plus_eur
    etf_arm_imposta = (etf_arm_plus * Decimal("0.26")).quantize(Decimal("0.01"))
    tot_div_esteri_lordo = sum((r.gross_eur for r in divs.stocks_by_country), Decimal(0))
    tot_div_esteri_wh = sum((r.wh_eur for r in divs.stocks_by_country), Decimal(0))
    tot_div_etf_arm = sum((r.gross_eur for r in divs.etf_arm_by_country), Decimal(0))
    tot_div_etf_arm_wh = sum((r.wh_eur for r in divs.etf_arm_by_country), Decimal(0))
    tot_staking = sum((r.amount_eur for r in activities.staking), Decimal(0))
    tot_bonus = sum((r.amount_eur for r in activities.bonus), Decimal(0))
    interessi = activities.interest_pos_eur

    w("## Compilazione 730 / Modello Redditi — dove scrivere questi valori\n\n")
    w("> Dal 2025 il Modello 730 ammette i quadri **T, M, D, W** in alternativa\n"
      "> a **RT, RM, RL, RW** del Modello Redditi PF. Compila uno solo dei due.\n\n")

    w("### Se usi il Modello 730\n\n")

    w("**Quadro T — Plusvalenze di natura finanziaria (Sez. II — sostitutiva 26%)**\n\n")
    w("| Rigo | Colonna | Descrizione | Valore EUR |\n|---|---|---|---:|\n")
    w(f"| T11 | 1 | Totale corrispettivi (azioni, CFD, ETF ARM minus, pag. sost. div., stamp duty) | {_f(fin_corrispettivi)} |\n")
    w(f"| T11 | 2 | Totale costi o valori di acquisto | {_f(fin_costo)} |\n")
    w("\n**Quadro T — Sez. V (cripto-attività 26%)**\n\n")
    w("| Rigo | Colonna | Descrizione | Valore EUR |\n|---|---|---|---:|\n")
    w(f"| T41 | 3 | Totale corrispettivi cripto anno 2025 | {_f(cry_corrispettivi)} |\n")
    w(f"| T41 | 4 | Totale costi cripto anno 2025 | {_f(cry_costo)} |\n\n")

    w("**Quadro M — Redditi soggetti a imposta sostitutiva (Sez. II-A, rigo M31)**\n\n")
    w("> Una **riga M31 separata per ogni combinazione Tipo+Stato estero**. "
      "Reddito da arrotondare all'unità di EURO; aliquota 26%.\n\n")
    w("| Rigo | Tipo | Stato | Reddito EUR | Aliquota |\n|---|---|---|---:|---:|\n")
    # ETF ARM plus + divid ETF ARM => Tipo B, Stato 040 (Irlanda) per default eToro
    etf_arm_total_per_country: dict[tuple[str, str], Decimal] = {}
    for r in divs.etf_arm_by_country:
        key = (r.iso, r.ade_code)
        etf_arm_total_per_country[key] = etf_arm_total_per_country.get(key, Decimal(0)) + r.gross_eur
    # Aggiungo le plusvalenze ETF ARM alla riga IE (Stato 040) se presente, altrimenti nuova
    if etf_arm_plus > 0:
        ie_key = ("IE", "040")
        etf_arm_total_per_country[ie_key] = etf_arm_total_per_country.get(ie_key, Decimal(0)) + etf_arm_plus
    for (iso, code), val in sorted(etf_arm_total_per_country.items()):
        w(f"| M31 | B | {iso} {code} | {_f(val)} | 26 |\n")
    # Tipo H = dividendi esteri stocks
    for r in divs.stocks_by_country:
        w(f"| M31 | H | {r.iso} {r.ade_code} | {_f(r.gross_eur)} | 26 |\n")
    # Tipo I = interessi (Cipro = eToro Europe Ltd, codice 101; ma se trattati come bond IE: 040)
    if interessi > 0:
        w(f"| M31 | I | CY 101 | {_f(interessi)} | 26 |\n")
    w("\n")

    w("**Quadro D — Altri redditi (rigo D5 — attività occasionali)**\n\n")
    w("| Rigo | Col. 1 (Tipo) | Col. 2 Reddito EUR | Col. 3 Spese | Col. 4 Ritenute |\n|---|---|---:|---:|---:|\n")
    w(f"| D5 | 2 (lavoro autonomo non abituale) | {_f(tot_bonus)} | 0,00 | 0,00 |\n\n")
    if tot_staking > 0:
        w(f"> **Staking ({_f(tot_staking)} EUR)**: la classificazione fiscale è dibattuta. "
          "Tasse Trading lo include in D5 cumulato; alternative: D2 (altri redditi di capitale) o "
          "non dichiarato fino a istruzioni AdE.\n\n")

    w("**Quadro W — Investimenti esteri (monitoraggio + IVAFE)**\n\n")
    w("> Una riga W1, W2, … per ogni segmento di possesso. Il tool emette\n"
      "> una **riga aggregata** in `quadri/quadro_rw.csv`. Per il dettaglio per-ISIN\n"
      "> con giorni di possesso vedere il facsimile di Tasse Trading.\n\n")
    if quadri.rw:
        r0 = quadri.rw[0]
        w("| Rigo | Codice bene (col.3) | Stato (col.4) | Quota (col.5) | Criterio (col.6) | Valore iniziale (col.7) | Valore finale (col.8) | Giorni (col.10) |\n")
        w("|---|---|---|---:|---|---:|---:|---:|\n")
        w(f"| W1 | {r0.codice_individuazione} | {r0.codice_stato} | 100 | 1 (costo) | {_f(r0.valore_iniziale_eur)} | {_f(r0.valore_finale_eur)} | {r0.giorni} |\n\n")

    w("### Se usi il Modello Redditi PF\n\n")

    w("**Quadro RT — Plusvalenze di natura finanziaria**\n\n")
    w("| Rigo | Colonna | Descrizione | Valore EUR |\n|---|---|---|---:|\n")
    w(f"| RT11 | 1 | Totale corrispettivi Sez. II-A (26%) | {_f(fin_corrispettivi)} |\n")
    w(f"| RT11 | 2 | Totale costi Sez. II-A | {_f(fin_costo)} |\n")
    w(f"| RT41 | 3 | Totale corrispettivi cripto 2025 (Sez. V-A) | {_f(cry_corrispettivi)} |\n")
    w(f"| RT41 | 4 | Totale costi cripto 2025 | {_f(cry_costo)} |\n")
    if cry_pnl > 0:
        w(f"| RT57 | 2 | Plusvalenza Sez. V-A | {_f(cry_pnl)} |\n")
    elif cry_pnl < 0:
        w(f"| RT57 | 1 | Minusvalenza Sez. V-A | {_f(-cry_pnl)} |\n")
    w("\n> Eventuali eccedenze minusvalenze anni precedenti vanno in **RT13** (Sez. II-A) "
      "o **RT43** (Sez. V-A) solo se regolarmente dichiarate negli anni di formazione.\n\n")

    w("**Quadro RM — Redditi soggetti a imposta sostitutiva (Sez. V, rigo RM12)**\n\n")
    w("> Stessa logica di M31 del 730: una riga RM12 per ogni Tipo + Stato estero.\n"
      "> CSV completo in `quadri/quadro_rm.csv` (totale righe: "
      f"{len(quadri.rm)}).\n\n")
    if quadri.rm:
        tot_imposta_rm = sum((r.imposta_eur for r in quadri.rm), Decimal(0))
        w(f"- Totale imposta sostitutiva 26% dovuta (somma RM12 col.5): **{_f(tot_imposta_rm)} EUR**\n\n")

    w("**Quadro RL — Altri redditi (Sez. I-A — redditi di capitale)**\n\n")
    if quadri.rl:
        w(f"> Il tool produce **{len(quadri.rl)} righe RL** (vedi `quadri/quadro_rl.csv`).\n"
          "> Tipicamente codice 5 (utili da partecipazione estera) per i dividendi non in RM.\n\n")

    w("**Quadro RW — Monitoraggio fiscale + IVAFE**\n\n")
    if quadri.rw:
        r0 = quadri.rw[0]
        w("| Rigo | Codice bene (col.3) | Stato (col.4) | Quota possesso (col.5) | Criterio (col.6) | Valore iniziale (col.7) | Valore finale (col.8) | Giorni (col.10) |\n")
        w("|---|---|---|---:|---|---:|---:|---:|\n")
        w(f"| RW1 | {r0.codice_individuazione} | {r0.codice_stato} | 100 | 1 (costo) | {_f(r0.valore_iniziale_eur)} | {_f(r0.valore_finale_eur)} | {r0.giorni} |\n\n")

    w("**Quadro CE — Credito imposta estera**\n\n")
    if quadri.ce:
        tot_wh_ce = sum((r.imposta_estera_eur for r in quadri.ce), Decimal(0))
        w(f"> {len(quadri.ce)} righe CE in `quadri/quadro_ce.csv` (una per Stato). "
          f"Totale ritenute estere recuperabili: **{_f(tot_wh_ce)} EUR**.\n\n")

    w("### Riepilogo imposte dovute (calcolo informativo)\n\n")
    imposta_sost_fin = max(Decimal(0), (fin_corrispettivi - fin_costo)) * Decimal("0.26")
    imposta_sost_cry = max(Decimal(0), cry_pnl) * Decimal("0.26")
    w("| Imposta | Base imponibile EUR | Aliquota | Imposta EUR |\n|---|---:|---:|---:|\n")
    w(f"| Sostitutiva RT II-A / T11 (finanziarie) | {_f(max(Decimal(0), fin_corrispettivi - fin_costo))} | 26% | {_f(imposta_sost_fin.quantize(Decimal('0.01')))} |\n")
    w(f"| Sostitutiva RT V-A / T41 (cripto) | {_f(max(Decimal(0), cry_pnl))} | 26% | {_f(imposta_sost_cry.quantize(Decimal('0.01')))} |\n")
    w(f"| Sostitutiva RM / M31 — ETF ARM plusvalenze | {_f(etf_arm_plus)} | 26% | {_f(etf_arm_imposta)} |\n")
    w(f"| Sostitutiva RM / M31 — dividendi esteri stocks (lordo) | {_f(tot_div_esteri_lordo)} | 26% | {_f((tot_div_esteri_lordo * Decimal('0.26')).quantize(Decimal('0.01')))} |\n")
    w(f"| Sostitutiva RM / M31 — dividendi ETF ARM | {_f(tot_div_etf_arm)} | 26% | {_f((tot_div_etf_arm * Decimal('0.26')).quantize(Decimal('0.01')))} |\n")
    w(f"| Sostitutiva RM / M31 — interessi | {_f(interessi)} | 26% | {_f((interessi * Decimal('0.26')).quantize(Decimal('0.01')))} |\n")
    w(f"| Credito d'imposta CE — ritenute già subite all'estero | | | -{_f(abs(tot_div_esteri_wh) + abs(tot_div_etf_arm_wh))} |\n\n")
    w("> Lo Stato di **Cipro** (`101`) è il paese del broker eToro Europe Ltd.; "
      "lo Stato del titolo (es. `040` Irlanda per ETF UCITS) si usa nella colonna 2 di M31/RM12.\n\n")

    # Quadri summary
    w("## Righe quadri (estratto)\n\n")
    w(f"- Righe Quadro RL: **{len(quadri.rl)}**\n")
    w(f"- Righe Quadro RM (ETF distrib.): **{len(quadri.rm)}**\n")
    w(f"- Sezioni Quadro RT: **{len(quadri.rt)}**\n")
    for sec in quadri.rt:
        w(f"  - RT {sec.section}: corrispettivi {_f(sec.corrispettivi_eur)} — "
          f"costo {_f(sec.costo_eur)} — plus/minus **{_f(sec.plus_minus_eur)}**\n")
    w(f"- Righe Quadro RW: **{len(quadri.rw)}** _(MVP: solo riga aggregata)_\n")
    w(f"- Righe Quadro CE: **{len(quadri.ce)}**\n\n")

    w("> CSV completi nelle cartelle `quadri/` accanto a questo file.\n")
    return out.getvalue()

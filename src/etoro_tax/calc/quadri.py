"""Build per-quadro line lists (CE / RL / RM / RT / RW) ready for export."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from decimal import Decimal
from typing import Any

from ..classification import country_from_isin, etf_regime, is_italian_isin
from ..fx import usd_to_eur
from ..model import Dataset
from .aggregates import trade_cost_proceeds_eur


Z = Decimal("0")
Q = Decimal("0.01")


@dataclass
class QuadroRL_Row:
    isin: str | None
    nome_strumento: str
    codice_stato: str
    nome_stato: str
    data: str
    tipo_reddito: str
    reddito_eur: Decimal


@dataclass
class QuadroRM_Row:
    isin: str | None
    nome_strumento: str
    data: str
    tipo: str
    codice_stato: str
    ammontare_eur: Decimal
    aliquota_pct: Decimal
    imposta_eur: Decimal


@dataclass
class QuadroRT_Section:
    section: str
    label: str
    corrispettivi_eur: Decimal
    costo_eur: Decimal
    plus_minus_eur: Decimal


@dataclass
class QuadroRW_Row:
    isin: str | None
    nome_strumento: str
    codice_individuazione: str
    codice_stato: str
    valore_iniziale_eur: Decimal
    valore_finale_eur: Decimal
    giorni: int
    ivafe_eur: Decimal | None
    codice_ic: str
    regime_fiscalita: str


@dataclass
class QuadroCE_Row:
    isin: str | None
    nome_strumento: str
    codice_stato: str
    reddito_estero_eur: Decimal
    imposta_estera_eur: Decimal


@dataclass
class Quadri:
    rl: list[QuadroRL_Row] = field(default_factory=list)
    rm: list[QuadroRM_Row] = field(default_factory=list)
    rt: list[QuadroRT_Section] = field(default_factory=list)
    rw: list[QuadroRW_Row] = field(default_factory=list)
    ce: list[QuadroCE_Row] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "rl": [_d(r) for r in self.rl],
            "rm": [_d(r) for r in self.rm],
            "rt": [_d(r) for r in self.rt],
            "rw": [_d(r) for r in self.rw],
            "ce": [_d(r) for r in self.ce],
        }


def _d(obj) -> dict:
    return {k: (str(v) if isinstance(v, Decimal) else v) for k, v in asdict(obj).items()}


RL_TIPO_GENERICO = "1"
RL_TIPO_DIVIDENDO_ESTERO = "5"


def build_quadri(ds: Dataset) -> Quadri:
    q = Quadri()

    # --- RL Sez I-A: staking + dividendi esteri di azioni (non ETF) -----------
    for a in ds.activities:
        if a.type != "Staking":
            continue
        q.rl.append(QuadroRL_Row(
            isin=None,
            nome_strumento=a.details.split("/")[0] if a.details else "Staking",
            codice_stato="069",
            nome_stato="Stati Uniti d'America",
            data=a.date.strftime("%d.%m.%Y"),
            tipo_reddito=RL_TIPO_GENERICO,
            reddito_eur=usd_to_eur(a.amount_usd, a.date).quantize(Q),
        ))

    for d in ds.dividends:
        if d.type.lower() in ("etf", "etfs", "cfd"):
            continue
        if is_italian_isin(d.isin):
            continue
        iso, code, name = country_from_isin(d.isin)
        gross = usd_to_eur(d.net_div_usd + d.wh_usd, d.date)
        q.rl.append(QuadroRL_Row(
            isin=d.isin,
            nome_strumento=d.instrument,
            codice_stato=code,
            nome_stato=name,
            data=d.date.strftime("%d.%m.%Y"),
            tipo_reddito=RL_TIPO_DIVIDENDO_ESTERO,
            reddito_eur=gross.quantize(Q),
        ))

    # --- RM Sez II-A: ETF distributions + ETF ARM plusvalenze (sost. 26%) ----
    for d in ds.dividends:
        if d.type.lower() not in ("etf", "etfs"):
            continue
        iso, code, name = country_from_isin(d.isin)
        gross = usd_to_eur(d.net_div_usd + d.wh_usd, d.date)
        imposta = (gross * Decimal("0.26")).quantize(Q)
        q.rm.append(QuadroRM_Row(
            isin=d.isin,
            nome_strumento=d.instrument,
            data=d.date.strftime("%d.%m.%Y"),
            tipo="B",
            codice_stato=code,
            ammontare_eur=gross.quantize(Q),
            aliquota_pct=Decimal("26.00"),
            imposta_eur=imposta,
        ))

    # ETF ARM capital gains (positive only) -> RM
    for p in ds.closed_positions:
        if p.type.lower() != "etf":
            continue
        regime = etf_regime(p.isin)
        if regime not in ("ARM", "ETC"):
            continue
        cost, proceeds = trade_cost_proceeds_eur(p)
        pnl = proceeds - cost
        if pnl <= 0:
            continue
        iso, code, name = country_from_isin(p.isin)
        q.rm.append(QuadroRM_Row(
            isin=p.isin,
            nome_strumento=p.action,
            data=p.close_date.strftime("%d.%m.%Y"),
            tipo="B",
            codice_stato=code,
            ammontare_eur=pnl.quantize(Q),
            aliquota_pct=Decimal("26.00"),
            imposta_eur=(pnl * Decimal("0.26")).quantize(Q),
        ))

    # --- RT (capital gains): sezione II-A (azioni/CFD + ETF ARM in perdita +
    #     ETF NON-ARM) e sezione V-A (cripto) ----------------------------------
    az_cost = az_proc = az_pnl = Z
    crypto_cost = crypto_proc = crypto_pnl = Z

    for p in ds.closed_positions:
        cost, proceeds = trade_cost_proceeds_eur(p)
        pnl = proceeds - cost
        t = p.type.lower()
        if t == "crypto":
            crypto_cost += cost
            crypto_proc += proceeds
            crypto_pnl += pnl
            continue
        if t == "etf":
            regime = etf_regime(p.isin)
            if regime in ("ARM", "ETC") and pnl > 0:
                continue  # gia' contato in RM
        az_cost += cost
        az_proc += proceeds
        az_pnl += pnl

    q.rt.append(QuadroRT_Section("II-A",
        "Plus/minus su azioni, CFD, ETF non armonizzati e minusvalenze ETF ARM",
        az_proc.quantize(Q), az_cost.quantize(Q), az_pnl.quantize(Q)))
    q.rt.append(QuadroRT_Section("V-A", "Plus/minus criptovalute",
        crypto_proc.quantize(Q), crypto_cost.quantize(Q), crypto_pnl.quantize(Q)))

    # --- RW summary row -------------------------------------------------------
    q.rw.append(QuadroRW_Row(
        isin=None,
        nome_strumento="Aggregato conto eToro (vedi dettaglio per-posizione esterno)",
        codice_individuazione="1",
        codice_stato="244",
        valore_iniziale_eur=ds.account.beginning_realized_eur,
        valore_finale_eur=ds.account.ending_realized_eur,
        giorni=365,
        ivafe_eur=None,
        codice_ic="2",
        regime_fiscalita="",
    ))

    # --- CE: ritenute estere per credito d'imposta ----------------------------
    by_country: dict[str, list[Decimal]] = {}
    by_country_name: dict[str, str] = {}
    for d in ds.dividends:
        if d.wh_usd <= 0:
            continue
        if is_italian_isin(d.isin):
            continue
        iso, code, name = country_from_isin(d.isin)
        gross = usd_to_eur(d.net_div_usd + d.wh_usd, d.date)
        wh = usd_to_eur(d.wh_usd, d.date)
        by_country.setdefault(code, [Z, Z])
        by_country[code][0] += gross
        by_country[code][1] += wh
        by_country_name[code] = name
    for code, (reddito, imposta) in sorted(by_country.items()):
        q.ce.append(QuadroCE_Row(
            isin=None,
            nome_strumento=f"Dividendi {by_country_name.get(code, code)}",
            codice_stato=code,
            reddito_estero_eur=reddito.quantize(Q),
            imposta_estera_eur=imposta.quantize(Q),
        ))

    return q

"""CLI entry point."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

from .calc.aggregates import (
    activity_breakdown,
    dividend_breakdown,
    financial_aggregates,
)
from .calc.quadri import build_quadri
from .compare import build_diff, render_diff_md
from .parsers.etoro_pdf import parse_etoro_taxreport
from .parsers.xlsx import parse_xlsx
from .report import render_markdown


def _find_input(in_dir: Path, pattern: str) -> Path | None:
    matches = sorted(in_dir.glob(pattern))
    return matches[0] if matches else None


def _decimal_default(o):
    if isinstance(o, Decimal):
        return str(o)
    raise TypeError(repr(o))


def _write_csv(path: Path, rows: list) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(asdict(rows[0]).keys())
    with path.open("w", newline="", encoding="utf-8") as fp:
        wr = csv.DictWriter(fp, fieldnames=fieldnames)
        wr.writeheader()
        for r in rows:
            d = asdict(r)
            for k, v in d.items():
                if isinstance(v, Decimal):
                    d[k] = str(v.quantize(Decimal("0.01")))
            wr.writerow(d)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="etoro-tax",
                                description="Generate Italian tax report from eToro annual statement")
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--year", type=int, required=False)
    args = p.parse_args(argv)

    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "quadri").mkdir(exist_ok=True)

    xlsx = _find_input(args.input, "etoro-account-statement-*.xlsx")
    if not xlsx:
        print(f"ERROR: no etoro-account-statement-*.xlsx in {args.input}", file=sys.stderr)
        return 2
    print(f"[+] Parsing XLSX: {xlsx.name}")
    ds = parse_xlsx(xlsx)
    print(f"[+] Using ECB EUR/USD daily reference rates for conversions")

    agg = financial_aggregates(ds)
    divs = dividend_breakdown(ds)
    acts = activity_breakdown(ds)
    quadri = build_quadri(ds)

    md = render_markdown(ds, agg, divs, acts, quadri)
    (args.output / "report.md").write_text(md, encoding="utf-8")
    print(f"[+] Wrote {args.output / 'report.md'}")

    _write_csv(args.output / "quadri" / "quadro_rl.csv", quadri.rl)
    _write_csv(args.output / "quadri" / "quadro_rm.csv", quadri.rm)
    _write_csv(args.output / "quadri" / "quadro_rt.csv", quadri.rt)
    _write_csv(args.output / "quadri" / "quadro_rw.csv", quadri.rw)
    _write_csv(args.output / "quadri" / "quadro_ce.csv", quadri.ce)
    (args.output / "quadri" / "quadri.json").write_text(
        json.dumps(quadri.to_dict(), indent=2, ensure_ascii=False, default=_decimal_default),
        encoding="utf-8",
    )

    summary = {
        "totals_eur": {
            "plus_minus_finanziarie": str(agg.total_pnl_eur),
            "plus_minus_etf_arm_to_rm": str(agg.etf_arm_plus_eur),
            "plus_minus_crypto": str(getattr(agg, "crypto", None).pnl_eur if getattr(agg, "crypto", None) else "0"),
            "dividends_italian_gross": str(divs.italian_gross_eur),
            "dividends_italian_wh": str(divs.italian_wh_eur),
            "dividends_foreign_stocks_gross": str(sum((r.gross_eur for r in divs.stocks_by_country), Decimal(0))),
            "dividends_etf_arm_gross": str(sum((r.gross_eur for r in divs.etf_arm_by_country), Decimal(0))),
            "interest_positive": str(acts.interest_pos_eur),
            "interest_negative": str(acts.interest_neg_eur),
            "staking_total": str(sum((r.amount_eur for r in acts.staking), Decimal(0))),
            "bonus_total": str(sum((r.amount_eur for r in acts.bonus), Decimal(0))),
        },
        "counts": {
            "closed_positions": len(ds.closed_positions),
            "activities": len(ds.activities),
            "dividends": len(ds.dividends),
            "rl_rows": len(quadri.rl),
            "rm_rows": len(quadri.rm),
        },
    }
    (args.output / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    # Optional cross-check against eToro PDF
    pdf = _find_input(args.input, "taxreport*.pdf") or _find_input(args.input, "*taxreport*.pdf")
    if pdf:
        print(f"[+] Cross-checking against {pdf.name}")
        et = parse_etoro_taxreport(pdf)
        diff = build_diff(agg, quadri, et)
        (args.output / "diff_etoro.md").write_text(render_diff_md(diff), encoding="utf-8")
        print(f"[+] Wrote {args.output / 'diff_etoro.md'}")
    else:
        print("[i] No taxreport.pdf in input — skipping eToro cross-check")

    print("Done.")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

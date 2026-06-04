# eToro Italian Tax Report

Tool Python (lanciabile via Docker o **direttamente nel browser**) che a partire
dai documenti annuali di eToro produce un report fiscale italiano stile
"Tasse Trading", con:

- Plusvalenze / minusvalenze per asset class (Azioni, CFD, ETF ARM/non-ARM, Crypto)
- Plusvalenze / minusvalenze valutarie (LIFO USD)
- Dividendi per paese con ritenute (italiani vs esteri, ETF inclusi)
- Staking, Bonus, Compensi
- Interessi attivi/passivi
- Righe pronte per i Quadri **CE / RL / RM / RT / RW** (CSV + JSON)
- Mappa **valore → rigo/colonna** per i Modelli **730** (T/M/D/W) e **Redditi PF** (RT/RM/RL/RW)
- Confronto (diff) fra i totali calcolati e il `taxreport.pdf` ufficiale di eToro

## Versione web (zero-install)

[https://giga89.github.io/etoro-ita-tax-report/](https://giga89.github.io/etoro-ita-tax-report/)

Carica l'XLSX (e opzionalmente il PDF), tutto gira **in locale nel tuo browser**
tramite [Pyodide](https://pyodide.org/) — nessun file viene mai inviato in rete.

## Input richiesti

Cartella `input/` con:

| File                                  | Obbligatorio | Note |
|---------------------------------------|--------------|------|
| `etoro-account-statement-*.xlsx`      | sì           | Fonte primaria dei dati (Account Activity, Closed Positions, Dividends, …) |
| `taxreport.pdf`                       | no           | Se presente, viene parsato e usato per generare il diff |

## Output

Cartella `output/`:

- `report.md` / `report.html` — report leggibile (sezioni stile Tasse Trading)
- `quadri/quadro_rl.csv`, `quadro_rm.csv`, `quadro_rt.csv`, `quadro_rw.csv`, `quadro_ce.csv`
- `quadri/quadri.json` — tutti i quadri serializzati
- `diff_etoro.md` — confronto fra calcoli locali e taxreport.pdf di eToro (se fornito)
- `summary.json` — totali principali in formato machine-readable

## Esecuzione via Docker

```bash
docker build -t etoro-tax .
docker run --rm \
  -v "$PWD/input_2025:/data/input:ro" \
  -v "$PWD/output_2025:/data/output" \
  etoro-tax --year 2025
```

## Esecuzione locale (sviluppo)

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m etoro_tax \
  --input  input_2025 \
  --output output_2025 \
  --year   2025
```

## Note metodologiche

- **Cambio EUR**: per ogni operazione viene usato il cambio USD/EUR riportato
  nello stesso XLSX di eToro (colonne `FX rate at open` / `FX rate at close`,
  oppure il cambio della riga di Account Activity), senza richiamare cambi BCE
  esterni. Questo replica il comportamento di Tasse Trading sui dati 2025.
- **Classificazione ETF ARM / non-ARM**: lista statica in
  `src/etoro_tax/data/etf_classification.yaml`, da estendere se compaiono nuovi ISIN.
- **LIFO valutario**: implementato sulla valuta USD del conto, in base alle entrate
  (dividendi, staking, depositi, chiusure posizioni) e alle uscite (aperture
  posizioni, fees). Mappato in modo conforme alla sezione "Dettaglio LIFO Valutario"
  del report Tasse Trading.
- **IVAFE / quadro RW per-posizione**: non implementato in v1 (richiederebbe la
  valorizzazione giornaliera di ogni posizione aperta). Il quadro RW prodotto in
  questa versione riporta i totali aggregati.

## Stato e limitazioni note (v0.2)

Il tool è ora allineato a Tasse Trading 2025 sui numeri principali:

| Voce                                | Calcolato | Tasse Trading | Match |
|-------------------------------------|----------:|--------------:|:-----:|
| ETF ARM plusvalenze → RM 26%        | 1.618,06  | 1.618,06      | ✅ |
| Plus/minus criptovalute             | 544,57    | 544,57        | ✅ |
| Dividendi italiani lordi            | 45,90     | 45,90         | ✅ |
| Dividendi italiani ritenuta         | 11,93     | 11,93         | ✅ |
| Dividendi esteri stocks lordi       | 699,31    | 699,30        | ✅ |
| Dividendi ETF ARM lordi             | 92,60     | 92,60         | ✅ |
| Staking                             | 210,80    | 210,78        | ✅ |
| Bonus / Compensi                    | 173,42    | 173,42        | ✅ |
| Interessi attivi                    | 9,14      | 9,15          | ✅ |

**Implementato**:
- Cambi BCE giornalieri EUR/USD (file statico `data/ecb_usd_eur.csv`, 2018-2025).
  Forward-fill su weekend/festivi.
- Split asimmetrico ETF ARM: plusvalenze → Quadro RM31 (sostitutiva 26%);
  minusvalenze restano in Quadro RT (compensabili).

**Limitazioni residue rispetto al format eToro `taxreport.pdf`**:

1. **Foreign stock dividends RL vs RM**: eToro classifica certi dividendi esteri
   in RM31 (codici tipo H/G) anziché RL. Tasse Trading invece li mette in
   RL Sez. I-A (codice 5 = utili da partecipazione estera). Il tool segue la
   convenzione Tasse Trading.
2. **Quadro RW per-ISIN + IVAFE**: la v1 emette una sola riga aggregata.
3. **LIFO valutario USD**: non implementato.
4. **Giacenza media cripto giornaliera**: non implementata.

Fuori scope v1: PDF precompilati 730 / Modello Redditi (richiedono template AdE).

### Aggiornare i cambi BCE

Per aggiornare il file dei cambi BCE quando esce un nuovo anno fiscale:

```bash
curl -s 'https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?startPeriod=2018-01-01&endPeriod=2026-12-31&format=csvdata' \
  | python3 -c "import csv, sys; r=csv.DictReader(sys.stdin); print('date,usd_per_eur'); [print(f\"{x['TIME_PERIOD']},{x['OBS_VALUE']}\") for x in r]" \
  > src/etoro_tax/data/ecb_usd_eur.csv
```


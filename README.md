# Zippto Night Owl

**Question:** Zippto (a 10-minute grocery app) launched 00:00–04:00 IST delivery and ran a free-delivery experiment. Are late-night orders making or losing money?

## Decision (3 Lines)
1. **Charge the Rs 25 night delivery fee** to all users (free delivery's lift faded from 37% in Week 1 to ~0% in Week 8 and reduced contribution by Rs 7.47/user).
2. **Pause night delivery in Gurugram and Hyderabad**, where all 8 night stores fail break-even even with the Rs 25 fee.
3. **Keep Bengaluru open and put Mumbai on 4-week probation** (at 93.1% retention, Bengaluru earns ~Rs 64,500 in W1–8 while Mumbai is near break-even at ~Rs 2,200 and ~-Rs 2,900 in W5–8; pause any Mumbai store below ~37 orders/night for 2 consecutive weeks).

## Key Links
- **Live Dashboard:** [Zippto Night Owl Dashboard](https://zippto-night-owl-ixvwsnapptegcjmc6bzhusw.streamlit.app/)
- **Full Report:** [docs/report.pdf](docs/report.pdf) ([docs/report.md](docs/report.md))
- **1-Page CFO Memo:** [docs/cfo_memo.pdf](docs/cfo_memo.pdf) ([docs/cfo_memo.md](docs/cfo_memo.md))
- **12 Business Answers:** [answers.md](answers.md)

## How to Run
### Dashboard only (no `data/` required)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

### Full pipeline, analyses, docs & tests (requires `data/`)
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe run.py data
.\.venv\Scripts\python.exe export_data.py data
.\.venv\Scripts\python.exe make_quality_report.py data
.\.venv\Scripts\python.exe analysis\unit_economics.py data
.\.venv\Scripts\python.exe analysis\experiment.py data
.\.venv\Scripts\python.exe analysis\day_behaviour.py data
.\.venv\Scripts\python.exe analysis\forecast.py data
.\.venv\Scripts\python.exe build_docs.py
.\.venv\Scripts\python.exe -m pytest -v
```

## Folder Map
- `app.py`, `dashboard/metrics.py` — 7-tab Streamlit dashboard and pure pandas metric functions.
- `app_data/` — Compact exported CSVs (`orders.csv.gz`, `users.csv`, `stores.csv`) used by the dashboard.
- `sql/01_clean.sql`, `sql/02_questions.sql` — SQLite cleaning pipeline and 12 business questions.
- `pipeline.py`, `run.py`, `export_data.py`, `make_quality_report.py` — Core ETL and data quality scripts.
- `analysis/` — Unit economics, experiment readout, day behaviour, and 4-week demand forecast.
- `outputs/` — Computed CSV tables consumed by the dashboard and report builder.
- `docs/` — CFO memo, full report, walkthrough guides (`explain_step1.md`–`4.md`), charts, and screenshots.
- `tests/` — Automated `pytest` suites (`test_pipeline.py`, `test_analysis.py`, `test_dashboard.py`, `test_step4.py`).

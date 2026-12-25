# Zippto Night Owl

End-to-end analysis of Zippto's 00:00–04:00 IST late-night delivery launch and free-delivery experiment.

## Setup
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Run Order
```powershell
.\.venv\Scripts\python.exe run.py data
.\.venv\Scripts\python.exe export_data.py data
.\.venv\Scripts\python.exe make_quality_report.py data
.\.venv\Scripts\python.exe analysis\unit_economics.py data
.\.venv\Scripts\python.exe analysis\experiment.py data
.\.venv\Scripts\python.exe analysis\day_behaviour.py data
.\.venv\Scripts\python.exe analysis\forecast.py data
.\.venv\Scripts\python.exe build_docs.py
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## File Map
- `sql/01_clean.sql`, `sql/02_questions.sql`: SQLite cleaning pipeline and 12 business questions.
- `pipeline.py`, `run.py`: Reusable database builder (`build_db`) and CLI runner.
- `export_data.py`, `app_data/`: Compact dashboard exports (`orders.csv.gz`, `users.csv`, `stores.csv`).
- `make_quality_report.py`, `docs/data_quality.md`: Computed data quality report.
- `analysis/`: `unit_economics.py`, `experiment.py`, `day_behaviour.py`, `forecast.py`.
- `outputs/`: Generated CSV tables for unit economics, experiment, day behaviour, and forecast.
- `dashboard/metrics.py`, `app.py`: Pure pandas dashboard metrics and 7-tab Streamlit UI.
- `build_docs.py`: Generates `docs/cfo_memo.md/.pdf` (1 page) and `docs/report.md/.pdf` (7 pages).
- `docs/`: Walkthrough guides (`explain_step1.md`–`explain_step4.md`), `ai_log.md`, `ai_judgment.md`, `charts/`, `screenshots/`, `pdf_preview/`.
- `tests/`: `test_pipeline.py`, `test_analysis.py`, `test_dashboard.py`, `test_step4.py`.

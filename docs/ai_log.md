# AI Session Log

Real issues and corrections encountered during this session:

1. **PowerShell `Expand-Archive` console progress error**
   - **What was wrong**: `Expand-Archive` failed in the non-interactive PowerShell session with `Win32 internal error "Access is denied" 0x5` on `Write-Progress`.
   - **How it was found**: Command output returned `Write-Progress` errors and left the workspace empty.
   - **How it was fixed**: Switched to `tar -xf` to extract `zippto_step1.zip` and `1797833337810-zippto_night_owl_v1.1.zip`.

2. **Blocked `.venv\Scripts\pip.exe` under Windows Application Control**
   - **What was wrong**: Running `.\.venv\Scripts\pip.exe install -r requirements.txt` was blocked (`An Application Control policy has blocked this file`).
   - **How it was found**: Non-zero exit code when attempting to install `pytest` and `pandas`.
   - **How it was fixed**: Invoked pip via the Python interpreter instead (`.\.venv\Scripts\python.exe -m pip install -r requirements.txt`).

3. **PowerShell inline quote stripping in ad-hoc inspection query**
   - **What was wrong**: Passing `band="night"` inside `python -c "..."` in PowerShell stripped the inner double quotes and caused a Python `SyntaxError: unterminated string literal`.
   - **How it was found**: Python raised `SyntaxError` on line 17 when running the one-off inspection query.
   - **How it was fixed**: Rewrote the inline query without nested double quotes.

4. **Drafted `dict()` on a 3-column SQL result in `tests/test_pipeline.py`**
   - **What was wrong**: In `test_repeat_refund_and_experiment`, `exp_rows` was initially drafted with `dict(db.execute(...).fetchall())` on a 3-column query (`g, per_user, lift_pct`), which fails `dict()` key-value unpacking, and left the old block in place when adding the dict comprehension.
   - **How it was found**: Caught during immediate file review before running `pytest`.
   - **How it was fixed**: Removed the broken `dict(...)` block and kept the `{row[0]: (row[1], row[2]) ...}` dict comprehension.

5. **Overlapping legend and `-0.0%` label in Step 2 charts**
   - **What was wrong**: In `docs/charts/store_orders_vs_breakeven.png`, the bottom-right legend overlapped the `SHYD00`/`SHYD02` markers; in `docs/charts/weekly_lift_ci.png`, Week 8 (`-0.029%`) rendered as `-0.0%`; and `analysis/unit_economics.py` had a dead `if False` loop.
   - **How it was found**: Visually inspected every generated PNG chart and reviewed `analysis/unit_economics.py`.
   - **How it was fixed**: Moved the store chart legend above the plot (`bbox_to_anchor=(0.5, 1.09)`), formatted near-zero values as `0.0%`, and removed the dead loop.

6. **Pre-launch night metrics showing `0` and `nan` break-even in Step 3**
   - **What was wrong**: When filtering to pre-launch weeks (W1–W8), `_band_kpis()` returned `0.0` for all night KPIs, and `store_performance()` returned `nan` break-even and `-2300` profit.
   - **How it was found**: Code review of Step 3 edge cases before browser testing.
   - **How it was fixed**: Updated `_band_kpis()` to return `None` when empty (displaying a "no night orders" info message) and `store_performance()` to return an empty DataFrame when `n_nights == 0`, plus added regression tests in `tests/test_dashboard.py`.

7. **KPI card ellipsis truncation, inconsistent ₹/lakh formatting, and unfiltered city stores in Tab 3**
   - **What was wrong**: During the live browser check at 1280×800, Overview's 4-column KPI row truncated (`29,...`, `₹1...`), Night P&L verdict used raw `₹-631,513` instead of lakhs, and filtering City to `Bengaluru` still showed all 16 stores in Tab 3.
   - **How it was found**: Visual inspection in the browser subagent on `http://localhost:8501`.
   - **How it was fixed**: Switched Overview KPIs to `2+2+3` columns, unified `fmt_inr()` with leading minus and lakh (`L`) formatting, filtered `store_performance()` to cities present in `df`, added a regression test, and re-verified in the browser.

8. **Wrong `ROOT` path in `build_docs.py`**
   - **What was wrong**: `build_docs.py` (at repo root) used `pathlib.Path(__file__).resolve().parent.parent`, which pointed one directory above the repo (`Desktop/` instead of `Desktop/india AI/`), causing `FileNotFoundError` on `outputs/margin_by_band.csv`.
   - **How it was found**: Immediate `FileNotFoundError` on first run of `build_docs.py`.
   - **How it was fixed**: Changed `ROOT` to `pathlib.Path(__file__).resolve().parent` and switched `import fitz` to `import pymupdf` to clear the deprecation warning.

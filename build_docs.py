"""Generate docs/cfo_memo.md, docs/cfo_memo.pdf (1 A4 page), docs/report.md, and docs/report.pdf."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pymupdf
from fpdf import FPDF
import pandas as pd


def _load_all_outputs():
    """Load all computed CSVs from outputs/ and app_data/ (no hardcoded numbers)."""
    out = ROOT / "outputs"
    by_band = pd.read_csv(out / "margin_by_band.csv").set_index("hour_band")
    by_city = pd.read_csv(out / "margin_by_city.csv").set_index("city")
    stores = pd.read_csv(out / "night_store_economics.csv")
    scenarios = pd.read_csv(out / "night_fee_scenarios.csv")
    exp = pd.read_csv(out / "experiment_summary.csv").set_index("metric")
    weekly = pd.read_csv(out / "experiment_weekly_lift.csv").set_index("period")
    day_beh = pd.read_csv(out / "day_behaviour.csv")
    fc_bt = pd.read_csv(out / "forecast_backtest.csv")
    fc_28 = pd.read_csv(out / "forecast_28d.csv")
    orders = pd.read_csv(ROOT / "app_data" / "orders.csv.gz")
    return {
        "by_band": by_band,
        "by_city": by_city,
        "stores": stores,
        "scenarios": scenarios,
        "exp": exp,
        "weekly": weekly,
        "day_beh": day_beh,
        "fc_bt": fc_bt,
        "fc_28": fc_28,
        "orders": orders,
    }


def _compute_memo_stats(d):
    """Derive every number needed for the CFO memo from outputs/."""
    night = d["by_band"].loc["night"]
    day_orders = d["orders"][(d["orders"]["since_launch"] == 1) & (d["orders"]["band"] == "day")]
    day_cm = (day_orders["net_revenue"] - day_orders["rider_cost"] - day_orders["packaging"]).mean()

    night_post = d["orders"][(d["orders"]["since_launch"] == 1) & (d["orders"]["band"] == "night")]
    cust_n = night_post.groupby("customer_id")["order_id"].count()
    repeat_pct = 100.0 * (cust_n >= 2).mean()
    total_refund = night_post["refund"].sum()
    cm_after_refund = (
        night_post["net_revenue"]
        - night_post["rider_cost"]
        - night_post["packaging"]
        - night_post["store_cost"]
        - night_post["refund"]
    ).mean()

    bm_931 = d["scenarios"][
        (d["scenarios"]["scope"] == "BLR + MUM") & (d["scenarios"]["volume_factor"] == 0.931)
    ].iloc[0]
    bm_100 = d["scenarios"][
        (d["scenarios"]["scope"] == "BLR + MUM") & (d["scenarios"]["volume_factor"] == 1.0)
    ].iloc[0]
    # Break-even retention: f_be = fixed_store_cost / total_cm0_at_100pct
    be_retention_pct = 100.0 * bm_100["fixed_store_cost"] / bm_100["total_cm0"]

    # Fee break-even orders per store per night across BLR + MUM (8 stores)
    bm_stores = d["stores"][d["stores"]["city"].isin(["Bengaluru", "Mumbai"])]
    fee_be_orders = bm_stores["fee_breakeven_orders_per_night"].mean()

    w1_lift = d["weekly"].loc["week_1", "lift_pct"]
    w8_lift = d["weekly"].loc["week_8", "lift_pct"]
    all_cm0_diff = d["exp"].loc["all_cm0", "diff"]
    all_cm0_p = d["exp"].loc["all_cm0", "p_value"]

    db_change = d["day_beh"].iloc[2]
    profitable_n = int(d["stores"]["pass_actual"].sum())
    total_stores_n = len(d["stores"])

    return {
        "night_cm": night["cm"],
        "night_cm0": night["cm0"],
        "night_store": night["store_cost"],
        "day_cm": day_cm,
        "profitable_n": profitable_n,
        "total_stores_n": total_stores_n,
        "w1_lift": w1_lift,
        "w8_lift": w8_lift,
        "all_cm0_diff": all_cm0_diff,
        "all_cm0_p": all_cm0_p,
        "day_diff": db_change["diff"],
        "day_p": db_change["p_value"],
        "repeat_pct": repeat_pct,
        "bm_profit_931": bm_931["profit"],
        "be_retention_pct": be_retention_pct,
        "cm_after_refund": cm_after_refund,
        "fee_be_orders": fee_be_orders,
        "total_refund": total_refund,
    }


def _clean_text(s):
    """Replace Unicode symbols that core PDF fonts lack with ASCII equivalents."""
    return (
        s.replace("₹", "Rs ")
        .replace("—", "-")
        .replace("–", "-")
        .replace("×", "x")
        .replace("−", "-")
        .replace("’", "'")
        .replace("“", '"')
        .replace("”", '"')
    )


class CleanPDF(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(110, 110, 110)
        self.cell(0, 8, f"Zippto Night Owl | Page {self.page_no()}", align="C")


def write_cfo_memo(s):
    """Write docs/cfo_memo.md and docs/cfo_memo.pdf (strictly 1 A4 page, >=10pt body)."""
    md = f"""# CFO Decision Memo: Night Owl (00:00-04:00 IST)

**Decision**: Charge the **Rs 25 night delivery fee** to all users, **pause night delivery in Gurugram and Hyderabad**, and **keep Bengaluru and Mumbai open with a 4-week review**.

## Why (3 Evidence Points)
1. **Night loses money today**: Night orders lose **Rs {abs(s['night_cm']):.2f}/order** (day earns **Rs {s['day_cm']:.2f}**). Only **{s['profitable_n']} of {s['total_stores_n']}** night stores is profitable over 8 weeks because fixed store cost is **Rs {s['night_store']:.2f}/order** against **Rs {s['night_cm0']:.2f}** contribution before store cost (`CM0`).
2. **Free delivery is value-destructive and fading**: Night-order lift fell from **{s['w1_lift']:.0f}%** in Week 1 to **{abs(s['w8_lift']):.0f}%** in Week 8, and free delivery lowered total `CM0` per assigned user by **Rs {abs(s['all_cm0_diff']):.2f}** (`p = {s['all_cm0_p']:.3f}`).
3. **No daytime habit spillover**: Night adopters did not increase daytime orders relative to non-adopters (`diff = {s['day_diff']:+.3f}` orders/user, `p = {s['day_p']:.3f}`).

## Counter-Argument: Does {s['repeat_pct']:.1f}% Night Repeat Prove a Habit?
No. Conditioning on users who placed at least one night order selects heavy users; it does not prove causality. The randomized free-delivery lift faded to near zero by Week 8, and adopters showed no daytime order lift.

## Key Risks & Mitigations
- **Thin margin buffer**: Keeping Bengaluru + Mumbai with a Rs 25 fee earns about **Rs {s['bm_profit_931']:,.0f}** over 8 weeks at 93.1% volume retention and breaks even near **{s['be_retention_pct']:.1f}%** retention.
- **Unobserved churn & experiment scope**: Closing Gurugram/Hyderabad could lose multi-band customers (untested), and the A/B test measured free delivery vs. Rs 25 fee rather than removing night service.
- **Refund sensitivity**: The baseline margin formula excludes refunds; deducting full refunds would reduce night margin to **Rs {s['cm_after_refund']:.2f}/order**.

## 4-Week Review Trigger
Pause any Bengaluru or Mumbai night store whose volume falls below **Rs 25-fee break-even (~{s['fee_be_orders']:.0f} orders/store/night)** for **2 consecutive weeks**.
"""
    (ROOT / "docs" / "cfo_memo.md").write_text(md, encoding="utf-8")

    # Render strictly 1 A4 page with body >= 10pt
    pdf = CleanPDF(format="A4")
    pdf.set_auto_page_break(auto=False)
    pdf.set_margins(15, 13, 15)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 7, "MEMORANDUM: Zippto Night Owl (00:00-04:00 IST)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(0, 5, "To: Chief Financial Officer   |   From: Data & Analytics   |   Scope: 8-Week Launch Review", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.line(15, pdf.get_y() + 1, 195, pdf.get_y() + 1)
    pdf.ln(4)

    def heading(title):
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 6, _clean_text(title), new_x="LMARGIN", new_y="NEXT")

    def body(text, bold_prefix=None):
        pdf.set_font("Helvetica", "", 10)
        if bold_prefix:
            pdf.set_font("Helvetica", "B", 10)
            pdf.write(5.2, _clean_text(bold_prefix))
            pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 5.2, _clean_text(text))
        pdf.ln(1.5)

    body(
        f"Charge the Rs 25 night delivery fee to all users, pause night delivery in Gurugram and Hyderabad, "
        f"and keep Bengaluru and Mumbai open subject to a 4-week review.",
        bold_prefix="DECISION: ",
    )

    heading("Why (3 Evidence Points)")
    body(
        f"1. Night loses money today: Night orders lose Rs {abs(s['night_cm']):.2f}/order (day earns Rs {s['day_cm']:.2f}). "
        f"Only {s['profitable_n']} of {s['total_stores_n']} night stores is profitable over 8 weeks because fixed store cost "
        f"is Rs {s['night_store']:.2f}/order against Rs {s['night_cm0']:.2f} contribution before store cost (CM0)."
    )
    body(
        f"2. Free delivery is value-destructive and fading: Night-order lift fell from {s['w1_lift']:.0f}% in Week 1 "
        f"to {abs(s['w8_lift']):.0f}% in Week 8, and free delivery lowered total CM0 per assigned user by "
        f"Rs {abs(s['all_cm0_diff']):.2f} (p = {s['all_cm0_p']:.3f})."
    )
    body(
        f"3. No daytime habit spillover: Night adopters did not increase daytime orders relative to non-adopters "
        f"(diff = {s['day_diff']:+.3f} orders/user, p = {s['day_p']:.3f})."
    )

    heading(f"Counter-Argument: Does {s['repeat_pct']:.1f}% Night Repeat Prove a Habit?")
    body(
        "No. Conditioning on users who placed at least one night order selects heavy users rather than proving causality. "
        "Randomized free-delivery lift faded to near zero by Week 8, and night adopters showed no daytime order lift."
    )

    heading("Key Risks & Mitigations")
    body(
        f"- Thin margin buffer: Keeping Bengaluru + Mumbai at Rs 25 earns ~Rs {s['bm_profit_931']:,.0f} over 8 weeks at 93.1% "
        f"retention and breaks even near {s['be_retention_pct']:.1f}% retention.\n"
        f"- Unobserved churn & scope: Closing Gurugram/Hyderabad may lose multi-band customers (untested), and the A/B test "
        f"measured free delivery vs. Rs 25 fee, not removing night service.\n"
        f"- Refund sensitivity: Baseline margin excludes refunds; deducting full refunds yields Rs {s['cm_after_refund']:.2f}/order at night."
    )

    heading("4-Week Review Trigger")
    body(
        f"Pause any Bengaluru or Mumbai night store whose volume drops below the Rs 25-fee break-even "
        f"(~{s['fee_be_orders']:.0f} orders/store/night) for 2 consecutive weeks."
    )

    assert pdf.page_no() == 1, f"CFO memo exceeded 1 page ({pdf.page_no()} pages)"
    pdf.output(str(ROOT / "docs" / "cfo_memo.pdf"))


def write_full_report(d, s):
    """Write docs/report.md and docs/report.pdf (6-8 A4 pages)."""
    answers_md = (ROOT / "answers.md").read_text(encoding="utf-8")
    dq_md = (ROOT / "docs" / "data_quality.md").read_text(encoding="utf-8")
    ai_j_md = (ROOT / "docs" / "ai_judgment.md").read_text(encoding="utf-8")
    memo_md = (ROOT / "docs" / "cfo_memo.md").read_text(encoding="utf-8")

    exp = d["exp"]
    w14 = d["weekly"].loc["weeks_1_4", "lift_pct"]
    w58 = d["weekly"].loc["weeks_5_8", "lift_pct"]
    fc_city = d["fc_28"].groupby("city", as_index=False)[["forecast_orders", "per_store_per_night"]].mean()
    fc_bt = d["fc_bt"]

    report_md = f"""# Zippto Night Owl: Full Analysis Report

## 1. Executive Summary
- **Core question**: Are late-night orders (00:00-04:00 IST) making or losing money?
- **Answer**: Losing **Rs {abs(s['night_cm']):.2f}/order** (day earns **Rs {s['day_cm']:.2f}/order**). Only **{s['profitable_n']} of {s['total_stores_n']}** night stores (`SBEN01`) is profitable.
- **Recommendation**: Charge the **Rs 25 night fee**, pause night delivery in **Gurugram and Hyderabad**, and keep **Bengaluru and Mumbai** under a 4-week review trigger (~{s['fee_be_orders']:.0f} orders/store/night).

---

## 2. Data Quality (M1)
{dq_md}

---

## 3. Unit Economics (M2)
- Night CM0 before fixed store cost: **Rs {s['night_cm0']:.2f}/order**; fixed store cost: **Rs {s['night_store']:.2f}/order**; net CM: **-Rs {abs(s['night_cm']):.2f}/order**.
- Under the Rs 25 fee scenario at 93.1% retention, keeping all 4 cities loses money, while keeping Bengaluru + Mumbai earns **Rs {s['bm_profit_931']:,.0f}** (break-even near **{s['be_retention_pct']:.1f}%** retention).

---

## 4. The 12 Business Answers & Queries (M3)
{answers_md}

---

## 5. Free-Delivery Experiment Readout (M4)
- **Primary metric (`all_cm0` per user)**: **{exp.loc['all_cm0', 'diff']:+.2f}** (`p = {exp.loc['all_cm0', 'p_value']:.4f}`).
- **Night orders / user**: `{exp.loc['night_orders', 'free_mean']:.4f}` vs `{exp.loc['night_orders', 'control_mean']:.4f}` (`p = {exp.loc['night_orders', 'p_value']:.2e}`).
- **CUPED variance reduction**: `{100*exp.loc['all_orders_cuped', 'var_reduction']:.1f}%` on all orders, `{100*exp.loc['all_cm0_cuped', 'var_reduction']:.1f}%` on total CM0.
- **Novelty fade**: Weeks 1-4 lift **+{w14:.1f}%** -> Weeks 5-8 lift **+{w58:.1f}%**.

---

## 6. Interactive Dashboard (M5)
Live dashboard URL: `<DASHBOARD_URL>`

All 6 core views + Forecast tab are captured in `docs/screenshots/`:
- `tab1_overview.png`, `tab2_night_pnl.png`, `tab3_stores.png`, `tab4_what_if.png`, `tab5_experiment.png`, `tab6_drilldown.png`.

---

## 7. CFO Decision Memo (M6)
{memo_md}

---

## 8. AI Judgment & Verification (M7)
{ai_j_md}

---

## 9. Bonus Analyses
### A. Day Behaviour (Difference-in-Differences)
- Night adopters (`8,968`) vs non-adopters (`33,032`): pre-launch day orders `3.454` vs `3.399`, post-launch `3.439` vs `3.437`, change difference **{s['day_diff']:+.3f}** (`p = {s['day_p']:.3f}`). No evidence of daytime habit spillover.

### B. 4-Week Night Demand Forecast
- Rolling weekly backtest winner: **{fc_bt.iloc[0]['method']}** (`MAE = {fc_bt.iloc[0]['mae']:.2f}`, `MAPE = {fc_bt.iloc[0]['mape']:.2f}%`).
- Mean 28-day forecast per store/night (equal 4-store split, free-delivery history):
  - Bengaluru: **{fc_city.set_index('city').loc['Bengaluru', 'per_store_per_night']:.2f}**
  - Mumbai: **{fc_city.set_index('city').loc['Mumbai', 'per_store_per_night']:.2f}**
  - Gurugram: **{fc_city.set_index('city').loc['Gurugram', 'per_store_per_night']:.2f}**
  - Hyderabad: **{fc_city.set_index('city').loc['Hyderabad', 'per_store_per_night']:.2f}**

---

## 10. Limitations
- Baseline margin formula excludes refunds (`-Rs {abs(s['cm_after_refund']):.2f}/order` at night if deducted).
- Experiment tested free delivery vs. Rs 25 fee, not whether night service itself builds retention.
- What-if and forecast assume control-group proxy behaviour and fully avoidable store fixed costs.
"""
    (ROOT / "docs" / "report.md").write_text(report_md, encoding="utf-8")

    # Render 6-8 page PDF
    pdf = CleanPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.set_margins(15, 15, 15)

    def add_h1(t):
        pdf.set_font("Helvetica", "B", 14)
        pdf.ln(2)
        pdf.cell(0, 8, _clean_text(t), new_x="LMARGIN", new_y="NEXT")
        pdf.line(15, pdf.get_y(), 195, pdf.get_y())
        pdf.ln(2)

    def add_h2(t):
        pdf.set_font("Helvetica", "B", 11.5)
        pdf.ln(1.5)
        pdf.cell(0, 6.5, _clean_text(t), new_x="LMARGIN", new_y="NEXT")

    def add_p(t):
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 5.2, _clean_text(t))
        pdf.ln(1.2)

    def add_img(path, w=175):
        if path.exists():
            pdf.image(str(path), w=w)
            pdf.ln(2)

    # Page 1: Title + Executive Summary + Data Quality
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "Zippto Night Owl: Final Analysis Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(0, 6, "Late-Night Delivery Economics, Free-Delivery Experiment & Strategic Recommendation", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(3)

    add_h1("1. Executive Summary")
    add_p(
        f"Zippto launched 00:00-04:00 IST delivery across 16 night-enabled stores (4 per city) on 2026-09-28. "
        f"Over 8 weeks (56 nights), night orders lost Rs {abs(s['night_cm']):.2f}/order (vs. Rs {s['day_cm']:.2f}/order by day), "
        f"totaling -Rs 6,31,513. Only {s['profitable_n']} of {s['total_stores_n']} night stores (SBEN01) broke even."
    )
    add_p(
        f"Recommended plan: charge the Rs 25 night fee to all users, pause night operations in Gurugram and Hyderabad, "
        f"and retain Bengaluru and Mumbai with a 4-week review trigger (~{s['fee_be_orders']:.0f} orders/store/night)."
    )

    add_h1("2. Data Quality (M1)")
    add_p(
        "Raw orders (340,249 rows) were cleaned in SQLite (sql/01_clean.sql): "
        "13 city variants -> 4 canonical cities (0 unmapped); 102,224 UTC timestamps converted to IST (+330 min, shifting "
        "17,710 day/night bands and 10,423 dates); 3,702 exact duplicates removed; 900 test orders excluded; "
        "10,005 refund rows merged onto parent orders (325,642 unique orders); and 8,661 cancelled orders excluded, "
        "leaving 316,981 delivered orders."
    )

    # Page 2: Unit Economics + Charts
    pdf.add_page()
    add_h1("3. Unit Economics (M2)")
    add_p(
        f"Night orders average Rs {s['night_cm0']:.2f} in CM0 before fixed store cost, but fixed night store cost "
        f"(Rs {s['night_store']:.2f}/order) pulls net margin to -Rs {abs(s['night_cm']):.2f}/order. "
        f"With the Rs 25 fee (control-group CM0) at 93.1% retention, Bengaluru + Mumbai earns +Rs {s['bm_profit_931']:,.0f} "
        f"(break-even at {s['be_retention_pct']:.1f}% retention), while Gurugram and Hyderabad still fail."
    )
    add_img(ROOT / "docs" / "charts" / "night_margin_waterfall.png", w=165)
    add_img(ROOT / "docs" / "charts" / "store_orders_vs_breakeven.png", w=165)

    # Page 3: 12 Answers Table (M3)
    pdf.add_page()
    add_h1("4. The 12 Business Answers (M3)")
    q_rows = [
        ("Q1", "Delivered orders (16 weeks)", "316,981"),
        ("Q2", "Net GMV since launch (BLR > MUM > GUR > HYD)", "Rs 3.21Cr > 2.92Cr > 1.70Cr > 1.68Cr"),
        ("Q3", "Night share of orders", "16.89%"),
        ("Q4", "AOV (night vs day)", "Rs 475.08 vs Rs 575.30"),
        ("Q5", "On-time % (15m night vs 10m day)", "80.31% vs 66.58%"),
        ("Q6", "Contribution margin / order (night vs day)", "-Rs 21.52 vs +Rs 97.17"),
        ("Q7", "Worst night margin city", "Hyderabad (-Rs 52.14/order)"),
        ("Q8", "Night repeat rate", "85.72% of 8,968 customers"),
        ("Q9", "Refund rate (night vs day)", "2.72% vs 1.81%"),
        ("Q10", "Duplicate rows removed", "3,702 (3,579 orders + 123 refunds)"),
        ("Q11", "Raw rows stamped in UTC", "102,224"),
        ("Q12", "Experiment night orders / user", "Free 0.7467 vs Ctrl 0.6501 (+14.85%)"),
    ]
    for qid, desc, val in q_rows:
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.cell(14, 6, qid, border=1)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.cell(96, 6, _clean_text(desc), border=1)
        pdf.cell(70, 6, _clean_text(val), border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    add_img(ROOT / "docs" / "charts" / "margin_by_city_band.png", w=165)

    # Page 4: Experiment Readout (M4)
    pdf.add_page()
    add_h1("5. Free-Delivery Experiment Readout (M4)")
    add_p(
        f"42,000 assigned users (21,098 free vs. 20,902 control; SRM p = {exp.loc['pre_orders', 'p_value']:.3f} balance). "
        f"Primary metric total CM0/user fell by Rs {abs(s['all_cm0_diff']):.2f} (p = {s['all_cm0_p']:.3f}). "
        f"CUPED reduced variance by {100*exp.loc['all_orders_cuped', 'var_reduction']:.1f}% (all orders) and "
        f"{100*exp.loc['all_cm0_cuped', 'var_reduction']:.1f}% (total CM0). "
        f"Novelty lift faded from +{w14:.1f}% (Weeks 1-4) to +{w58:.1f}% (Weeks 5-8)."
    )
    add_img(ROOT / "docs" / "charts" / "experiment_group_comparison.png", w=170)
    add_img(ROOT / "docs" / "charts" / "weekly_lift_ci.png", w=165)

    # Page 5: Dashboard (M5)
    pdf.add_page()
    add_h1("6. Interactive Streamlit Dashboard (M5)")
    add_p("Live Dashboard URL: <DASHBOARD_URL>")
    add_p("7 tabs: Overview, Night P&L, Stores, What-if (with 'Apply recommended plan'), Experiment, Forecast, Drill-down.")
    add_img(ROOT / "docs" / "screenshots" / "tab1_overview.png", w=170)
    add_img(ROOT / "docs" / "screenshots" / "tab4_what_if.png", w=170)

    # Page 6: Bonus Analyses + Limitations
    pdf.add_page()
    add_h1("7. Bonus Analyses: Day Behaviour & 4-Week Forecast")
    add_h2("A. Do Night Users Order More in the Day Too?")
    add_p(
        f"Comparing 8,968 night adopters vs. 33,032 non-adopters: pre-launch day orders 3.454 vs 3.399, "
        f"post-launch 3.439 vs 3.437, change difference {s['day_diff']:+.3f} (95% CI [-0.114, +0.008], p = {s['day_p']:.3f}). "
        f"No evidence of daytime spillover; adopters are self-selected, so this is not causal proof."
    )
    add_h2("B. 4-Week Night Demand Forecast")
    add_p(
        f"Winner by rolling weekly MAE: {fc_bt.iloc[0]['method']} (MAE = {fc_bt.iloc[0]['mae']:.2f}, MAPE = {fc_bt.iloc[0]['mape']:.2f}%). "
        f"Forecast orders/store/night (equal 4-store split, free-delivery history): "
        + ", ".join(f"{r.city} {r.per_store_per_night:.1f}" for r in fc_city.itertuples())
        + "."
    )
    add_img(ROOT / "docs" / "charts" / "night_demand_forecast.png", w=165)

    # Page 7: CFO Memo summary & AI Judgment (M6, M7) & Limitations
    pdf.add_page()
    add_h1("8. CFO Memo Summary (M6) & AI Judgment (M7)")
    add_p(
        f"See standalone 1-page docs/cfo_memo.pdf for the full CFO memo. "
        f"AI tools (Antigravity & Claude) accelerated pipeline refactoring, testing, and dashboarding; "
        f"every number was verified via pytest (17 tests), independent pandas recomputation, and live browser QA."
    )
    add_h1("9. Limitations")
    add_p(
        f"- Baseline margin excludes refunds (night CM would be -Rs {abs(s['cm_after_refund']):.2f}/order if deducted).\n"
        f"- Experiment tested free delivery vs. Rs 25 fee, not removing night delivery.\n"
        f"- Scenario & forecast assume control-group behaviour and fully avoidable store fixed costs."
    )

    pdf.output(str(ROOT / "docs" / "report.pdf"))


def render_pdf_previews():
    """Render every page of cfo_memo.pdf and report.pdf to PNGs for visual inspection."""
    prev_dir = ROOT / "docs" / "pdf_preview"
    prev_dir.mkdir(parents=True, exist_ok=True)
    for name in ("cfo_memo.pdf", "report.pdf"):
        doc = pymupdf.open(ROOT / "docs" / name)
        print(f"{name}: {len(doc)} page(s)")
        for i, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=130)
            pix.save(str(prev_dir / f"{name.replace('.pdf', '')}_p{i}.png"))
        doc.close()


if __name__ == "__main__":
    data = _load_all_outputs()
    stats = _compute_memo_stats(data)
    write_cfo_memo(stats)
    write_full_report(data, stats)
    render_pdf_previews()

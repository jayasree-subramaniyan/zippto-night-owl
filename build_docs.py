"""Generate docs/cfo_memo.md/.pdf (1 A4 page) and standalone docs/report.md/.pdf (10-12 A4 pages)."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import pymupdf
from fpdf import FPDF

DASHBOARD_URL = "https://zippto-night-owl-ixvwsnapptegcjmc6bzhusw.streamlit.app/"
REPO_URL = "https://github.com/jayasree-subramaniyan/zippto-night-owl"


def _load_all_outputs():
    """Load all computed CSVs from outputs/ and app_data/."""
    out = ROOT / "outputs"
    return {
        "by_band": pd.read_csv(out / "margin_by_band.csv").set_index("hour_band"),
        "by_city": pd.read_csv(out / "margin_by_city.csv").set_index("city"),
        "stores": pd.read_csv(out / "night_store_economics.csv"),
        "scenarios": pd.read_csv(out / "night_fee_scenarios.csv"),
        "city_split": pd.read_csv(out / "city_fee_split.csv").set_index(["period", "city"]),
        "exp": pd.read_csv(out / "experiment_summary.csv").set_index("metric"),
        "weekly": pd.read_csv(out / "experiment_weekly_lift.csv").set_index("period"),
        "day_beh": pd.read_csv(out / "day_behaviour.csv"),
        "fc_bt": pd.read_csv(out / "forecast_backtest.csv"),
        "fc_28": pd.read_csv(out / "forecast_28d.csv"),
        "orders": pd.read_csv(ROOT / "app_data" / "orders.csv.gz"),
    }


def _compute_stats(d):
    """Derive every number needed for memo and report from outputs/."""
    night = d["by_band"].loc["night"]
    day_orders = d["orders"][(d["orders"]["since_launch"] == 1) & (d["orders"]["band"] == "day")]
    day_cm = (day_orders["net_revenue"] - day_orders["rider_cost"] - day_orders["packaging"]).mean()

    night_post = d["orders"][(d["orders"]["since_launch"] == 1) & (d["orders"]["band"] == "night")]
    cust_n = night_post.groupby("customer_id")["order_id"].count()
    repeat_pct = 100.0 * (cust_n >= 2).mean()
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
    be_retention_pct = 100.0 * bm_100["fixed_store_cost"] / bm_100["total_cm0"]

    bm_stores = d["stores"][d["stores"]["city"].isin(["Bengaluru", "Mumbai"])]
    fee_be_orders = bm_stores["fee_breakeven_orders_per_night"].mean()
    mum_be_orders = d["stores"][d["stores"]["city"] == "Mumbai"]["fee_breakeven_orders_per_night"].mean()

    cs = d["city_split"]
    exp = d["exp"]
    db_change = d["day_beh"].iloc[2]

    return {
        "night_cm": night["cm"],
        "night_cm0": night["cm0"],
        "night_store": night["store_cost"],
        "day_cm": day_cm,
        "profitable_n": int(d["stores"]["pass_actual"].sum()),
        "total_stores_n": len(d["stores"]),
        "w1_lift": d["weekly"].loc["week_1", "lift_pct"],
        "w8_lift": d["weekly"].loc["week_8", "lift_pct"],
        "srm_p": exp.loc["srm", "p_value"],
        "pre_orders_p": exp.loc["pre_orders", "p_value"],
        "all_cm0_diff": exp.loc["all_cm0", "diff"],
        "all_cm0_p": exp.loc["all_cm0", "p_value"],
        "day_diff": db_change["diff"],
        "day_p": db_change["p_value"],
        "repeat_pct": repeat_pct,
        "bm_profit_931": bm_931["profit"],
        "blr_w18": cs.loc[("weeks_1_8", "Bengaluru"), "profit"],
        "mum_w18": cs.loc[("weeks_1_8", "Mumbai"), "profit"],
        "blr_w58": cs.loc[("weeks_5_8", "Bengaluru"), "profit"],
        "mum_w58": cs.loc[("weeks_5_8", "Mumbai"), "profit"],
        "be_retention_pct": be_retention_pct,
        "cm_after_refund": cm_after_refund,
        "fee_be_orders": fee_be_orders,
        "mum_be_orders": mum_be_orders,
    }


def _clean(s):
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
    """Write docs/cfo_memo.md and docs/cfo_memo.pdf (strictly 1 A4 page, >=10pt body, no CM0)."""
    md = f"""# CFO Decision Memo: Night Owl (00:00-04:00 IST)

**Decision**: Charge the **Rs 25 night delivery fee** to all users, **keep Bengaluru open**, **put Mumbai on 4-week probation** (pause if orders per store per night stay below its fee break-even, ~{s['mum_be_orders']:.0f}, for 2 consecutive weeks), and **pause night delivery in Gurugram and Hyderabad**.

## Why (3 Evidence Points)
1. **Night loses money today**: Night orders lose **Rs {abs(s['night_cm']):.2f}/order** (day earns **Rs {s['day_cm']:.2f}**). Only **{s['profitable_n']} of {s['total_stores_n']}** night stores is profitable over 8 weeks because fixed store cost is **Rs {s['night_store']:.2f}/order** against **Rs {s['night_cm0']:.2f}** margin before store cost.
2. **Free delivery lowers profit and its lift is fading**: Night-order lift fell from **{s['w1_lift']:.0f}%** in Week 1 to **{abs(s['w8_lift']):.0f}%** in Week 8, and free delivery lowered total margin before store cost per assigned user by **Rs {abs(s['all_cm0_diff']):.2f}** (`p-value = {s['all_cm0_p']:.3f}`, meaning this drop is unlikely to be random chance).
3. **No daytime habit spillover**: Night adopters did not increase daytime orders relative to non-adopters (`diff = {s['day_diff']:+.3f}` orders/user, `p-value = {s['day_p']:.3f}`).

## Counter-Argument: Does {s['repeat_pct']:.1f}% Night Repeat Prove a Habit?
No. Conditioning on users who placed at least one night order selects heavy users rather than proving causality. Randomized free-delivery lift faded to near zero by Week 8, and night adopters showed no daytime order lift.

## Key Risks & Mumbai Probation
- **Mumbai is near break-even**: At 93.1% volume retention with the Rs 25 fee, Bengaluru earns **Rs {s['blr_w18']:,.0f}** in Weeks 1-8 (**Rs {s['blr_w58']:,.0f}** in Weeks 5-8), while Mumbai earns only **Rs {s['mum_w18']:,.0f}** in Weeks 1-8 and **-Rs {abs(s['mum_w58']):,.0f}** in Weeks 5-8. Combined BLR+MUM breaks even near **{s['be_retention_pct']:.1f}%** retention.
- **Unobserved churn & experiment scope**: Closing Gurugram/Hyderabad may lose multi-band customers (untested), and the A/B test compared free delivery vs. Rs 25 fee rather than removing night service.
- **Refund sensitivity**: Baseline margin excludes refunds; deducting full refunds yields **-Rs {abs(s['cm_after_refund']):.2f}/order** at night.

## 4-Week Probation Trigger (Mumbai)
Pause any Mumbai night store whose volume stays below its **Rs 25-fee break-even (~{s['mum_be_orders']:.0f} orders/store/night, the volume needed to cover the Rs 2,300 nightly store cost)** for **2 consecutive weeks**.
"""
    (ROOT / "docs" / "cfo_memo.md").write_text(md, encoding="utf-8")

    pdf = CleanPDF(format="A4")
    pdf.set_auto_page_break(auto=False)
    pdf.set_margins(14, 12, 14)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 13.5)
    pdf.cell(0, 6.5, "MEMORANDUM: Zippto Night Owl (00:00-04:00 IST)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(90, 90, 90)
    pdf.cell(0, 5, "To: Chief Financial Officer   |   From: Data & Analytics   |   Scope: 8-Week Launch Review", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.line(14, pdf.get_y() + 1, 196, pdf.get_y() + 1)
    pdf.ln(3.5)

    def heading(title):
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 5.5, _clean(title), new_x="LMARGIN", new_y="NEXT")

    def body(text, bold_prefix=None):
        pdf.set_font("Helvetica", "", 10)
        if bold_prefix:
            pdf.set_font("Helvetica", "B", 10)
            pdf.write(4.9, _clean(bold_prefix))
            pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 4.9, _clean(text))
        pdf.ln(1.3)

    body(
        f"Charge the Rs 25 night delivery fee to all users; KEEP Bengaluru; keep Mumbai ON PROBATION "
        f"for 4 weeks (pause if below ~{s['mum_be_orders']:.0f} orders/store/night for 2 consecutive weeks); "
        f"PAUSE night delivery in Gurugram and Hyderabad.",
        bold_prefix="DECISION: ",
    )

    heading("Why (3 Evidence Points)")
    body(
        f"1. Night loses money today: Night orders lose Rs {abs(s['night_cm']):.2f}/order (day earns Rs {s['day_cm']:.2f}). "
        f"Only {s['profitable_n']} of {s['total_stores_n']} night stores is profitable over 8 weeks because fixed store cost "
        f"is Rs {s['night_store']:.2f}/order against Rs {s['night_cm0']:.2f} margin before store cost."
    )
    body(
        f"2. Free delivery lowers profit and its lift is fading: Night-order lift fell from {s['w1_lift']:.0f}% in Week 1 "
        f"to {abs(s['w8_lift']):.0f}% in Week 8, and free delivery lowered total margin before store cost per assigned user by "
        f"Rs {abs(s['all_cm0_diff']):.2f} (p-value = {s['all_cm0_p']:.3f}, meaning unlikely to be random chance)."
    )
    body(
        f"3. No daytime habit spillover: Night adopters did not increase daytime orders relative to non-adopters "
        f"(diff = {s['day_diff']:+.3f} orders/user, p-value = {s['day_p']:.3f})."
    )

    heading(f"Counter-Argument: Does {s['repeat_pct']:.1f}% Night Repeat Prove a Habit?")
    body(
        "No. Conditioning on users who placed at least one night order selects heavy users rather than proving causality. "
        "Randomized free-delivery lift faded to near zero by Week 8, and night adopters showed no daytime order lift."
    )

    heading("Key Risks & Mumbai Probation")
    body(
        f"- Mumbai is near break-even: At 93.1% retention with Rs 25 fee, Bengaluru earns Rs {s['blr_w18']:,.0f} in Weeks 1-8 "
        f"(Rs {s['blr_w58']:,.0f} in Weeks 5-8), while Mumbai earns Rs {s['mum_w18']:,.0f} in Weeks 1-8 and -Rs {abs(s['mum_w58']):,.0f} "
        f"in Weeks 5-8. Combined BLR+MUM breaks even near {s['be_retention_pct']:.1f}% retention.\n"
        f"- Unobserved churn & scope: Closing Gurugram/Hyderabad may lose multi-band customers (untested), and the A/B test "
        f"measured free delivery vs. Rs 25 fee, not removing night service.\n"
        f"- Refund sensitivity: Baseline margin excludes refunds; deducting full refunds yields -Rs {abs(s['cm_after_refund']):.2f}/order at night."
    )

    heading("4-Week Probation Trigger (Mumbai)")
    body(
        f"Pause any Mumbai night store whose volume stays below its Rs 25-fee break-even "
        f"(~{s['mum_be_orders']:.0f} orders/store/night, the volume needed to cover Rs 2,300/night store cost) for 2 consecutive weeks."
    )

    assert pdf.page_no() == 1, f"CFO memo exceeded 1 page ({pdf.page_no()} pages)"
    pdf.output(str(ROOT / "docs" / "cfo_memo.pdf"))


def write_full_report(d, s):
    """Write standalone docs/report.md and 10-12 page docs/report.pdf."""
    answers_md = (ROOT / "answers.md").read_text(encoding="utf-8")
    dq_md = (ROOT / "docs" / "data_quality.md").read_text(encoding="utf-8")
    ai_j_md = (ROOT / "docs" / "ai_judgment.md").read_text(encoding="utf-8")
    memo_md = (ROOT / "docs" / "cfo_memo.md").read_text(encoding="utf-8")
    clean_sql = (ROOT / "sql" / "01_clean.sql").read_text(encoding="utf-8")
    q_sql = (ROOT / "sql" / "02_questions.sql").read_text(encoding="utf-8")

    # Parse Q1..Q12 SQL blocks from sql/02_questions.sql
    q_blocks = []
    for chunk in q_sql.split("-- Q"):
        chunk = chunk.strip()
        if chunk:
            lines = chunk.splitlines()
            q_blocks.append((f"Q{lines[0]}", "\n".join(lines[1:]).strip().rstrip(";")))

    exp = d["exp"]
    weekly = d["weekly"]
    fc_city = d["fc_28"].groupby("city", as_index=False)[["forecast_orders", "per_store_per_night"]].mean()
    fc_bt = d["fc_bt"]

    report_md = f"""# Zippto Night Owl: Standalone Analysis Report

- **Live Dashboard:** [{DASHBOARD_URL}]({DASHBOARD_URL})
- **Repository:** [{REPO_URL}]({REPO_URL})

## Executive Summary
- **Question:** Are late-night orders (00:00–04:00 IST) making or losing money?
- **Answer:** **Positive before store cost** (Rs {s['night_cm0']:.2f}/order), **negative after store cost** (-Rs {abs(s['night_cm']):.2f}/order vs. Rs {s['day_cm']:.2f}/order by day). Only {s['profitable_n']} of {s['total_stores_n']} night stores (`SBEN01`) is profitable.
- **Decision:** Charge **Rs 25**; **KEEP Bengaluru**; keep **Mumbai ON PROBATION for 4 weeks**; **PAUSE Gurugram and Hyderabad**.

---

## M1. Data Quality
{dq_md}

---

## M2. Unit Economics
Are night orders margin-positive? **Yes before fixed store cost (`CM0 = Rs {s['night_cm0']:.2f}/order`), no after fixed store cost (`CM = -Rs {abs(s['night_cm']):.2f}/order`).**

---

## M3. The 12 Business Answers & SQL Queries
{answers_md}

---

## M4. Free-Delivery Experiment Readout
- **Randomisation check:** Free `21,098` vs Control `20,902` (`SRM p = {s['srm_p']:.3f}`); pre-launch orders balance `3.408` vs `3.414` (`p = {s['pre_orders_p']:.3f}`).
- **Primary metric (`all_cm0` per user):** `{exp.loc['all_cm0', 'diff']:+.2f}` (`p = {exp.loc['all_cm0', 'p_value']:.4f}`).
- **Novelty fade:** Weeks 1–4 `+{weekly.loc['weeks_1_4', 'lift_pct']:.1f}%` -> Weeks 5–8 `+{weekly.loc['weeks_5_8', 'lift_pct']:.1f}%`.

---

## M5. Interactive Dashboard
Live URL: [{DASHBOARD_URL}]({DASHBOARD_URL})

---

## M6. CFO Decision Memo
{memo_md}

---

## M7. AI Judgment
{ai_j_md}

---

## Bonus Analyses & Limitations
- **Day behaviour (DiD):** Adopters (`8,968`) vs non-adopters (`33,032`): change `{s['day_diff']:+.3f}` (`p = {s['day_p']:.3f}`), not causal proof.
- **4-week forecast:** `{fc_bt.iloc[0]['method']}` (`MAE = {fc_bt.iloc[0]['mae']:.2f}`, `MAPE = {fc_bt.iloc[0]['mape']:.2f}%`).
"""
    (ROOT / "docs" / "report.md").write_text(report_md, encoding="utf-8")

    # Build 10-12 page standalone PDF with no near-empty pages
    pdf = CleanPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_margins(14, 14, 14)

    def h1(t):
        pdf.set_font("Helvetica", "B", 13.5)
        pdf.ln(2)
        pdf.cell(0, 7.5, _clean(t), new_x="LMARGIN", new_y="NEXT")
        pdf.line(14, pdf.get_y(), 196, pdf.get_y())
        pdf.ln(2)

    def h2(t):
        pdf.set_font("Helvetica", "B", 11)
        pdf.ln(1.5)
        pdf.cell(0, 6, _clean(t), new_x="LMARGIN", new_y="NEXT")

    def p(t):
        pdf.set_font("Helvetica", "", 9.8)
        pdf.multi_cell(0, 4.9, _clean(t))
        pdf.ln(1.2)

    def code_block(t):
        pdf.set_font("Courier", "", 7.5)
        pdf.set_fill_color(245, 245, 245)
        pdf.multi_cell(0, 3.8, _clean(t), fill=True)
        pdf.ln(1.5)

    def table(headers, rows, widths):
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.set_fill_color(235, 240, 247)
        for h, w in zip(headers, widths):
            pdf.cell(w, 6, _clean(str(h)), border=1, fill=True)
        pdf.ln()
        pdf.set_font("Helvetica", "", 8.2)
        for row in rows:
            for val, w in zip(row, widths):
                pdf.cell(w, 5.2, _clean(str(val)), border=1)
            pdf.ln()
        pdf.ln(2)

    def img(path, w=175):
        if path.exists():
            pdf.image(str(path), w=w)
            pdf.ln(2)

    # PAGE 1: Cover / Executive Summary / M1 Data Quality Table
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 17)
    pdf.cell(0, 9, "Zippto Night Owl: Final Analysis Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(80, 80, 80)
    pdf.cell(0, 5.5, f"Live Dashboard: {DASHBOARD_URL}", new_x="LMARGIN", new_y="NEXT", link=DASHBOARD_URL)
    pdf.cell(0, 5.5, f"GitHub Repo: {REPO_URL}", new_x="LMARGIN", new_y="NEXT", link=REPO_URL)
    pdf.set_text_color(0, 0, 0)
    pdf.ln(2)

    h1("Executive Summary")
    p(
        f"Zippto launched 00:00-04:00 IST delivery across 16 night-enabled stores on 2026-09-28. "
        f"Are night orders margin-positive? YES before fixed store cost (Rs {s['night_cm0']:.2f}/order), "
        f"NO after fixed store cost (-Rs {abs(s['night_cm']):.2f}/order vs. Rs {s['day_cm']:.2f}/order by day). "
        f"Only {s['profitable_n']} of {s['total_stores_n']} night stores (SBEN01) broke even."
    )
    p(
        f"Recommendation: Charge Rs 25 night fee; KEEP Bengaluru (~Rs {s['blr_w18']:,.0f} in W1-8); "
        f"keep Mumbai ON PROBATION for 4 weeks (~Rs {s['mum_w18']:,.0f} in W1-8, -Rs {abs(s['mum_w58']):,.0f} in W5-8; "
        f"pause if below ~{s['mum_be_orders']:.0f} orders/store/night for 2 consecutive weeks); PAUSE Gurugram and Hyderabad."
    )

    h1("M1. Data Quality")
    table(
        ["Issue", "Rows Affected", "Fix", "Why", "Before -> After"],
        [
            ["Duplicates", "3,702 (1,133 exact; 2,569 tz/city)", "ROW_NUMBER() rn=1", "TZ/city must match", "340,249 -> 336,547"],
            ["City spellings", "102,359 (13 variants -> 4)", "CASE LOWER(TRIM(city))", "Avoid split metrics", "340,249 -> 340,249"],
            ["UTC/IST mix", "102,224 UTC (17,710 band)", "+330m on '...Z'", "Single IST timeline", "340,249 -> 340,249"],
            ["Test orders", "900 rows (is_test != False)", "WHERE is_test='False'", "Exclude QA orders", "336,547 -> 335,647"],
            ["Refund rows", "10,005 (-R negative rows)", "Join -SUM(gmv)", "Inherit parent band", "335,647 -> 325,642"],
            ["Cancelled", "8,661 cancelled orders", "status='DELIVERED'", "Delivered only", "325,642 -> 316,981"],
        ],
        [24, 52, 38, 34, 34],
    )
    p("Caveat: Night orders have a 15-minute promise (80.31% on-time) vs. 10 minutes for day orders (66.58% on-time), so on-time % is not like-for-like.")

    # PAGE 2: M2 Unit Economics Tables
    pdf.add_page()
    h1("M2. Unit Economics")
    p(
        f"Direct answer: Night orders are margin-positive BEFORE fixed store cost (CM0 = Rs {s['night_cm0']:.2f}/order), "
        f"but margin-NEGATIVE AFTER fixed store cost (CM = -Rs {abs(s['night_cm']):.2f}/order)."
    )
    h2("Margin Build-Up by Hour Band (Since Launch)")
    band_rows = [
        [r.hour_band, f"{r.orders:,}", f"{r.gmv:.2f}", f"{r.net_revenue:.2f}", f"{r.rider_cost:.0f}", f"{r.cm0:.2f}", f"{r.store_cost:.2f}", f"{r.cm:.2f}"]
        for r in d["by_band"].reset_index().itertuples()
    ]
    table(["Band", "Orders", "GMV", "Net Rev", "Rider", "CM0", "Store", "CM"], band_rows, [24, 22, 22, 22, 20, 22, 22, 28])

    h2("Margin Build-Up by City (All Hours, Since Launch)")
    city_rows = [
        [r.city, f"{r.orders:,}", f"{r.gmv:.2f}", f"{r.net_revenue:.2f}", f"{r.rider_cost:.2f}", f"{r.cm0:.2f}", f"{r.store_cost:.2f}", f"{r.cm:.2f}"]
        for r in d["by_city"].reset_index().itertuples()
    ]
    table(["City", "Orders", "GMV", "Net Rev", "Rider", "CM0", "Store", "CM"], city_rows, [26, 22, 22, 22, 20, 22, 22, 26])

    h2("Night Store Break-Even Table (16 Stores, 56 Nights)")
    st_rows = [
        [r.store_id, r.city[:3], f"{r.orders:,}", f"{r.orders_per_night:.1f}", f"{r.avg_cm0:.2f}", f"{r.breakeven_per_night:.1f}" if hasattr(r, "breakeven_per_night") else f"{r.breakeven_orders_per_night:.1f}", f"{r.fee_breakeven_orders_per_night:.1f}", f"{r.profit:,.0f}"]
        for r in d["stores"].itertuples()
    ]
    table(["Store", "City", "Orders", "Ord/Night", "Avg CM0", "BE (Actual)", "BE (Rs 25)", "8w Profit"], st_rows, [22, 16, 20, 22, 22, 24, 24, 32])

    # PAGE 3: M2 Charts + BLR/MUM Split
    pdf.add_page()
    h2("Bengaluru vs. Mumbai Split (Rs 25 Fee, 93.1% Retention)")
    p(
        f"Weeks 1-8: Bengaluru +Rs {s['blr_w18']:,.0f}, Mumbai +Rs {s['mum_w18']:,.0f}. "
        f"Weeks 5-8: Bengaluru +Rs {s['blr_w58']:,.0f}, Mumbai -Rs {abs(s['mum_w58']):,.0f}. "
        f"This split is why Bengaluru stays open while Mumbai is placed on 4-week probation."
    )
    img(ROOT / "docs" / "charts" / "night_margin_waterfall.png", w=160)
    img(ROOT / "docs" / "charts" / "store_orders_vs_breakeven.png", w=160)

    # PAGE 4 & 5: M3 All 12 Answers + SQL from sql/02_questions.sql & Key Cleaning SQL
    pdf.add_page()
    h1("M3. The 12 Business Answers & SQL Queries")
    ans_texts = {
        "Q1": "316,981 delivered orders (16 weeks)",
        "Q2": "BLR Rs 3,21,23,772 > MUM Rs 2,91,64,027 > GUR Rs 1,70,17,373 > HYD Rs 1,68,15,853",
        "Q3": "16.89% night share of orders",
        "Q4": "AOV: night Rs 475.08, day Rs 575.30",
        "Q5": "On-time: night 80.31% (15m) vs day 66.58% (10m)",
        "Q6": "CM/order: night -Rs 21.52, day +Rs 97.17",
        "Q7": "Worst night city: Hyderabad (-Rs 52.14/order)",
        "Q8": "Night repeat: 85.72% of 8,968 customers",
        "Q9": "Refund rate: night 2.72%, day 1.81%",
        "Q10": "Duplicates removed: 3,702 (3,579 orders + 123 refunds)",
        "Q11": "UTC raw rows: 102,224",
        "Q12": "Experiment night orders/user: free 0.7467 vs ctrl 0.6501 (+14.85%)",
    }
    for qid, sql_txt in q_blocks:
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.cell(0, 5, _clean(f"{qid}: {ans_texts.get(qid, '')}"), new_x="LMARGIN", new_y="NEXT")
        code_block(sql_txt)

    h2("Key Cleaning SQL (from sql/01_clean.sql)")
    code_block(clean_sql)

    # PAGE 6-7: M4 Experiment Readout
    pdf.add_page()
    h1("M4. Free-Delivery Experiment Readout")
    p(
        f"Randomisation check: Free 21,098 vs Control 20,902 (SRM chi-square p = {s['srm_p']:.3f}; no SRM). "
        f"Pre-launch balance: orders/user {exp.loc['pre_orders', 'free_mean']:.3f} vs {exp.loc['pre_orders', 'control_mean']:.3f} (p = {s['pre_orders_p']:.3f}); "
        f"GMV/user Rs {exp.loc['pre_gmv', 'free_mean']:.2f} vs Rs {exp.loc['pre_gmv', 'control_mean']:.2f} (p = {exp.loc['pre_gmv', 'p_value']:.3f})."
    )
    def _fmt_p(p):
        return "<0.0001" if p < 0.0001 else f"{p:.4f}"

    exp_rows = []
    for k, lbl in [
        ("night_conv", "Night conversion"),
        ("night_orders", "Night orders / user"),
        ("day_orders", "Day orders / user"),
        ("all_orders", "All orders / user"),
        ("night_aov", "Night AOV (delta)"),
        ("all_aov", "All AOV (delta)"),
        ("night_cm0", "Night CM0 / user"),
        ("all_cm0", "Total CM0 / user (Primary)"),
    ]:
        r = exp.loc[k]
        exp_rows.append([lbl, f"{r['free_mean']:.4f}", f"{r['control_mean']:.4f}", f"{r['diff']:+.4f}", f"[{r['ci_low']:+.4f}, {r['ci_high']:+.4f}]", _fmt_p(r["p_value"])])
    table(["Metric", "Free", "Control", "Diff", "95% CI", "p-value"], exp_rows, [46, 22, 22, 22, 46, 24])

    w_rows = [
        [idx, f"{r['free_mean']:.4f}", f"{r['control_mean']:.4f}", f"{r['lift_pct']:+.2f}%", f"[{r['lift_ci_low']:+.1f}%, {r['lift_ci_high']:+.1f}%]", _fmt_p(r["p_value"])]
        for idx, r in weekly.iterrows()
    ]
    table(["Period", "Free", "Control", "Lift %", "95% CI", "p-value"], w_rows, [28, 24, 24, 24, 52, 30])
    p(
        f"Conclusion: Free delivery increased night orders by +14.85% overall, but the lift faded from +{s['w1_lift']:.1f}% (W1) "
        f"to {s['w8_lift']:.1f}% (W8) and reduced primary total CM0/user by Rs {abs(s['all_cm0_diff']):.2f} (p = {s['all_cm0_p']:.3f})."
    )
    img(ROOT / "docs" / "charts" / "weekly_lift_ci.png", w=160)

    # PAGE 7-9: M5 Live Dashboard & 6 ui2 Light-Theme Screenshots (2 per page)
    pdf.add_page()
    h1("M5. Interactive Dashboard (Night Owl Warm Portal)")
    p(f"Live Dashboard URL: {DASHBOARD_URL}")
    for idx, (cap, fname) in enumerate([
        ("Page 1: Home", "ui2_light/page1_home.png"),
        ("Page 2: Performance", "ui2_light/page2_performance.png"),
        ("Page 3: Economics (Night Economics & Stores)", "ui2_light/page3_economics.png"),
        ("Page 4: Planner (Scenario, Break-Even, Forecast)", "ui2_light/page4_planner.png"),
        ("Page 5: Experiment", "ui2_light/page5_experiment.png"),
        ("Page 6: Records (Paginated Drill-Down)", "ui2_light/page6_records.png"),
    ]):
        if idx in (2, 4):
            pdf.add_page()
        h2(cap)
        img(ROOT / "docs" / "screenshots" / fname, w=150)

    # PAGE 11: M6 Full Memo + M7 Full AI Judgment (clean plain text without raw markdown syntax)
    def _strip_md(txt):
        return re.sub(r"^(#{1,3}|>)\s*", "", txt, flags=re.MULTILINE).replace("**", "").replace("`", "")

    pdf.add_page()
    h1("M6. CFO Decision Memo (Full Text)")
    p(_strip_md(memo_md))
    h1("M7. AI Judgment")
    p(_strip_md(ai_j_md))

    # PAGE 11: Bonus Analyses & Limitations
    pdf.add_page()
    h1("Bonus Analyses & Limitations")
    h2("A. Do Night Users Order More in the Day Too?")
    db_rows = [
        [r.metric, f"{r.adopters_mean:.3f}", f"{r.others_mean:.3f}", f"{r.diff:+.3f}", f"[{r.ci_low:+.3f}, {r.ci_high:+.3f}]", _fmt_p(r.p_value)]
        for r in d["day_beh"].itertuples()
    ]
    table(["Metric", "Adopters (8,968)", "Others (33,032)", "Diff", "95% CI", "p-value"], db_rows, [46, 28, 28, 20, 38, 22])
    p("No evidence of daytime habit spillover; adopters are self-selected, so this is not causal proof.")

    h2("B. 4-Week Night Demand Forecast")
    bt_rows = [[r.method, f"{r.mae:.2f}", f"{r.mape:.2f}%"] for r in fc_bt.itertuples()]
    table(["Method", "MAE (orders/day)", "MAPE"], bt_rows, [70, 56, 56])
    fc_rows = [[r.city, f"{r.forecast_orders:.2f}", f"{r.per_store_per_night:.2f}"] for r in fc_city.itertuples()]
    table(["City", "Forecast Orders / Day", "Per Store / Night (4 stores)"], fc_rows, [56, 62, 64])
    img(ROOT / "docs" / "charts" / "night_demand_forecast.png", w=155)

    h2("Limitations")
    p(
        f"- Baseline margin excludes refunds (-Rs {abs(s['cm_after_refund']):.2f}/order at night if deducted).\n"
        f"- Experiment tested free delivery vs. Rs 25 fee, not removing night service.\n"
        f"- Scenario & forecast assume control-group behaviour, fully avoidable store fixed costs, and equal 4-store split."
    )

    pdf.output(str(ROOT / "docs" / "report.pdf"))


def render_pdf_previews():
    prev_dir = ROOT / "docs" / "pdf_preview"
    prev_dir.mkdir(parents=True, exist_ok=True)
    for f in prev_dir.glob("*.png"):
        f.unlink()
    for name in ("cfo_memo.pdf", "report.pdf"):
        doc = pymupdf.open(ROOT / "docs" / name)
        print(f"{name}: {len(doc)} page(s)")
        for i, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=120)
            pix.save(str(prev_dir / f"{name.replace('.pdf', '')}_p{i}.png"))
        doc.close()


if __name__ == "__main__":
    data = _load_all_outputs()
    stats = _compute_stats(data)
    write_cfo_memo(stats)
    write_full_report(data, stats)
    render_pdf_previews()

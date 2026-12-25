# Experiment Readout: Night Free Delivery (Step 2, Part B)

Unit of analysis: **assigned user** (`N = 42,000`, including users with zero orders as `0`).
Fixed store cost is excluded from user-level margin (`CM0`) because it does not depend on which group a user is in.

## 1. Randomization & Pre-Launch Balance

- **Sample Ratio Mismatch (SRM)**: Free delivery `21,098` vs Control `20,902` (chi-square = `0.915`, **p = 0.339**). No SRM detected.
- **Pre-launch orders/user**: Free `3.408` vs Control `3.414` (p = `0.826`).
- **Pre-launch GMV/user**: Free `₹1961.78` vs Control `₹1972.91` (p = `0.534`). Groups are well balanced.

## 2. Primary & Secondary Metrics (Since Launch)

| Metric | Free Delivery | Control | Diff (Free - Ctrl) | 95% CI | p-value |
|---|---:|---:|---:|---|---:|
| **Total CM0 / user (Primary)** | 364.3706 | 371.8357 | -7.4650 | [-13.7720, -1.1580] | 0.0204 |
| Night CM0 / user | 27.8211 | 40.2984 | -12.4774 | [-14.1554, -10.7993] | <0.0001 |
| Night orders / user | 0.7467 | 0.6501 | +0.0966 | [+0.0670, +0.1262] | <0.0001 |
| Night conversion | 0.2153 | 0.2118 | +0.0035 | [-0.0043, +0.0114] | 0.3773 |
| Day orders / user | 3.4539 | 3.4213 | +0.0326 | [-0.0260, +0.0912] | 0.2752 |
| All orders / user | 4.2006 | 4.0714 | +0.1292 | [+0.0635, +0.1949] | 0.0001 |
| Night AOV (delta method) | 475.5359 | 474.5427 | +0.9932 | [-4.2066, +6.1930] | 0.7081 |
| All AOV (delta method) | 558.5882 | 558.1477 | +0.4405 | [-2.1327, +3.0137] | 0.7372 |

![Group Comparison](charts/experiment_group_comparison.png)

## 3. CUPED Variance Reduction

| Metric | Raw Diff | CUPED Diff | CUPED p-value | Variance Reduction |
|---|---:|---:|---:|---:|
| All orders / user | +0.1292 | +0.1334 | <0.0001 | 32.3% |
| Total CM0 / user | -7.4650 | -6.2603 | 0.0213 | 28.7% |

- **Why CUPED does nothing for night metrics**: Night delivery did not exist before launch (`2026-09-28`), so pre-launch night orders and night `CM0` are `0` for every user (`Var(X) = 0`).

## 4. Novelty Effect & Fade (Weeks 1–8)

- **Weeks 1–4 lift**: **+22.4%** vs **Weeks 5–8 lift**: **+7.5%**.
- **Fade test** (`weeks 1–4 minus weeks 5–8` night orders per user): Free `+0.0424` vs Control `-0.0053` (diff `+0.0477`, **p = 5.47e-09**).

![Weekly Lift with 95% CI](charts/weekly_lift_ci.png)

## Limitations

- **Primary metric & multiple testing**: Many metrics are reported above; the **primary decision metric is total `CM0` per user** (`-₹7.47`, `p = 0.020`), evaluated before secondary metrics.
- **Week-8 lift is noisy, not proven zero**: Week 8 is a single noisy week (`0.0%` lift with a wide confidence interval); the correct conclusion is that the novelty lift is **fading** (from `22.4%` in weeks 1–4 to `7.5%` in weeks 5–8), not that it is proven zero.
- **What the experiment actually tests**: It tests **free night delivery vs. ₹25 fee**, not whether offering late-night service itself builds a long-term customer habit.
- **Fixed store costs excluded from user-level margin**: User-level `CM0` excludes the ₹2,300/store/night fixed cost because it is identical across experiment groups.

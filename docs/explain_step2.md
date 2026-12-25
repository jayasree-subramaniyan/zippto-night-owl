# Step 2 Explained: Unit Economics & Experiment Stats

Simple-English guide to every statistical concept used in `analysis/experiment.py` and `analysis/unit_economics.py`.

---

## 1. Key Concepts (Plain English + One Example Each)

1. **Sample Ratio Mismatch (SRM)**
   - **What it is**: A sanity check that the randomizer actually split users in the intended ratio (here 50/50).
   - **Example**: We expected 21,000 users in each group out of 42,000. We got `21,098` vs `20,902`. A chi-square test gives `p = 0.339`, meaning that small gap is normal coin-flip luck—not a bug.

2. **p-value**
   - **What it is**: How likely we'd see a difference this big (or bigger) if the true difference were actually zero. Small `p` (< 0.05) means "unlikely to be just luck."
   - **Example**: Night orders per user is `0.7467` vs `0.6501` (`p = 1.66e-10`), so the order lift is real. Pre-launch orders is `3.408` vs `3.414` (`p = 0.83`), meaning the groups started out balanced.

3. **Confidence Interval (95% CI)**
   - **What it is**: A plausible range for the true difference. If it doesn't cross `0`, the effect is statistically significant at 5%.
   - **Example**: Night orders difference is `+0.0966` with 95% CI `[+0.067, +0.126]`. We're 95% confident free delivery adds between 0.067 and 0.126 night orders per user.

4. **Delta Method (for Ratio Metrics like AOV)**
   - **What it is**: A way to get the standard error of a ratio (`total GMV / total orders`) when the randomization unit is the **user**, not the order. Since one user can place multiple orders, orders from the same user aren't independent.
   - **Example**: Night AOV is `₹475.54` vs `₹474.54` (`+₹0.99`, `p = 0.71`). Using user-level `Cov(orders, GMV)` via the delta method avoids underestimating the standard error.

5. **CUPED (Controlled-experiment Using Pre-Experiment Data)**
   - **What it is**: Subtracting each user's predictable pre-launch baseline (`theta * (X - mean(X))`) to shrink noise without changing the unbiased group comparison.
   - **Example**: Heavy daytime shoppers before launch also shop more after launch. Adjusting `all_orders` and `all_cm0` using pre-launch orders/CM0 cuts variance by **32.3%** and **28.7%**. For **night** metrics, CUPED does nothing because night delivery didn't exist before launch (`X = 0` for everyone).

6. **Novelty Effect & Fade**
   - **What it is**: Users try a new promo ("free night delivery") excitedly at first, then the extra demand wears off over time.
   - **Example**: Night-order lift started at **+36.6%** in Week 1, averaged **+22.4%** in Weeks 1–4, and dropped to **+7.5%** in Weeks 5–8 (fade test `p = 5.47e-09`).

---

## 2. Eight Likely Walkthrough Questions & Short Answers

1. **Why is `assigned user` the unit of analysis instead of `order`?**
   Because randomization happened at the user level (`experiment_assignment.csv`). Analyzing by order breaks independence (one power user contributes many correlated rows) and ignores non-orderers (`0`).

2. **Why exclude fixed store cost (`₹2,300/night`) from user-level experiment margin?**
   Because all 16 night stores stay open for both control and free-delivery users—fixed store cost does not change based on which group a user is assigned to.

3. **Why did free delivery *increase* orders (+14.85% night) but *decrease* `CM0` per user (-₹7.47)?**
   Because the control group pays the ₹25 delivery fee while the free-delivery group doesn't. Giving up ₹25 on every night order (including orders that would have happened anyway) costs more than the margin from the extra orders.

4. **Why is `all_cm0` per user the primary metric instead of `night_orders`?**
   The business question is whether the experiment makes or loses money overall (`total CM0 per user`), not just whether it drives free-delivery order volume.

5. **Why does CUPED help `all_orders` and `all_cm0` (~30% variance reduction) but not `night_orders`?**
   Night delivery launched on `2026-09-28`, so pre-launch night orders are `0` for all 42,000 users (`Var(X) = 0`, `theta = 0`).

6. **In Week 8 the lift is `0.0%`—does that prove the effect is permanently zero?**
   No. Week 8 is a single noisy week (`95% CI: [-7.5%, +7.4%]`). The right conclusion is that the lift is **fading** (22.4% in Weeks 1–4 vs 7.5% in Weeks 5–8).

7. **Why do Bengaluru and Mumbai pass break-even with the ₹25 fee while Gurugram and Hyderabad fail?**
   With the ₹25 fee (`control_cm0`), break-even is ~36–39 orders/night. Bengaluru and Mumbai stores average ~39–46 night orders/night, whereas Gurugram and Hyderabad average ~22–24/night.

8. **What happens if Zippto keeps only Bengaluru + Mumbai night stores and charges ₹25?**
   At `f = 0.931` (control-group order rate), BLR+MUM makes **+₹66,648** over 8 weeks. However, if volume drops further to `f = 0.838`, BLR+MUM loses **-₹42,939**, so profitability is sensitive to volume retention.

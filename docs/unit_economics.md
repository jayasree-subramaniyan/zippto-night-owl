# Unit Economics Report (Step 2, Part A)

All metrics cover **delivered orders since launch** (2026-09-28 onwards, 56 nights).

## 1. Margin Build-Up by Hour Band

| Hour Band | Orders | GMV (₹) | Discount (₹) | Net Rev (₹) | Rider (₹) | Pack (₹) | CM0 (₹) | Store (₹) | CM (₹) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| night | 29,343 | 475.08 | 10.84 | 113.71 | 58.00 | 7.00 | 48.71 | 70.23 | -21.52 |
| morning | 30,545 | 573.51 | 11.63 | 138.61 | 34.00 | 7.00 | 97.61 | 0.00 | 97.61 |
| afternoon | 39,435 | 579.37 | 11.73 | 139.88 | 34.00 | 7.00 | 98.88 | 0.00 | 98.88 |
| evening | 59,747 | 573.48 | 11.77 | 138.58 | 34.00 | 7.00 | 97.58 | 0.00 | 97.58 |
| late | 14,656 | 575.48 | 11.74 | 139.02 | 42.00 | 7.00 | 90.02 | 0.00 | 90.02 |

- Night orders earn **₹48.71** before fixed store costs (`CM0`), but fixed store cost (**₹70.23/order**) turns net contribution (`CM`) to **-₹21.52/order**, or **₹-631,513.43** total over 8 weeks.

![Night Order Margin Waterfall](charts/night_margin_waterfall.png)

![Margin by City and Hour Band](charts/margin_by_city_band.png)

## 2. Night Store Economics (16 Night-Enabled Stores, 56 Nights)

- Only **SBEN01** (Bengaluru) is profitable over 8 weeks (**+₹636.62**, 46.2 orders/night vs 46.0 break-even).
- Under the **₹25 night fee** (proxied by control-group `cm0`), all **8 Bengaluru and Mumbai** night stores pass break-even and all **8 Gurugram and Hyderabad** night stores fail — in weeks 1–8, weeks 1–4, and weeks 5–8.

![Store Orders vs Break-Even](charts/store_orders_vs_breakeven.png)

## 3. Scenario: ₹25 Night Fee for Everyone

| Scope | Volume Factor (f) | Projected Orders | Total CM0 (₹) | Fixed Store Cost (₹) | Projected Profit (₹) |
|---|---:|---:|---:|---:|---:|
| All 4 cities | 1.000 | 29,343 | 1,818,592.21 | 2,060,800.00 | -242,207.79 |
| All 4 cities | 0.931 | 27,318 | 1,693,109.35 | 2,060,800.00 | -367,690.65 |
| All 4 cities | 0.838 | 24,589 | 1,523,980.27 | 2,060,800.00 | -536,819.73 |
| All 4 cities | 0.744 | 21,831 | 1,353,032.60 | 2,060,800.00 | -707,767.40 |
| BLR + MUM | 1.000 | 19,043 | 1,178,353.93 | 1,030,400.00 | 147,953.93 |
| BLR + MUM | 0.931 | 17,729 | 1,097,047.51 | 1,030,400.00 | 66,647.51 |
| BLR + MUM | 0.838 | 15,958 | 987,460.60 | 1,030,400.00 | -42,939.40 |
| BLR + MUM | 0.744 | 14,168 | 876,695.33 | 1,030,400.00 | -153,704.67 |

- At `f = 0.931` (matching control-group order rate across 42,000 users), keeping all 4 cities loses **₹367,690.65**, whereas keeping only **Bengaluru + Mumbai** turns profitable at **+₹66,647.51** (though a sharper drop to `f = 0.838` yields **-₹42,939.40**).

## Limitations

- **Control-group proxy**: The ₹25 fee scenario assumes every user behaves like the control group; in practice, users exposed to free delivery for 8 weeks may react differently when a fee returns.
- **Avoidable fixed cost assumption**: Closing a night store is assumed to save the full ₹2,300/night immediately, ignoring sunk leases or minimum staffing commitments.
- **No demand spillover or churn modeled**: The scenario assumes closing Gurugram/Hyderabad night stores causes zero lost daytime retention or shifted demand.
- **Experiment scope**: The A/B test measures free night delivery vs. ₹25 fee, not whether having night service itself builds a long-term customer habit.

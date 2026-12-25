# Data Quality Report

Generated directly from the cleaned SQLite pipeline (`sql/01_clean.sql`).

## Cleaning Ledger

| Stage | Table | Row Count | Change |
|---|---|---:|---:|
| Raw input | `raw_orders` | 340,249 | — |
| Standardized types, cities, IST | `std` | 340,249 | 0 |
| Deduplicated by `order_id` | `dedup` | 336,547 | -3,702 |
| Removed test orders | `no_test` | 335,647 | -900 |
| Merged refund rows onto parent order | `orders_clean` | 325,642 | -10,005 |
| Delivered orders only (unit economics) | `econ` | 316,981 | -8,661 |

## Data Quality Issues & Fixes

### 1. Duplicate Rows
- **What it is**: Duplicate rows sharing the same `order_id` across order and refund records—1,133 exact raw copies and 2,569 non-exact copies differing in timestamp timezone (775), city spelling (1,022), or both (772).
- **Rows affected**: 3,702 duplicate rows (3,579 order rows and 123 refund rows).
- **Fix**: `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY created_ist)` keeping `rn = 1` in `dedup`.
- **Why that fix**: Deduplication runs *after* timezone and city standardization so UTC and IST copies of the same order match identically (0 conflicting duplicates remain).
- **Row counts**: 340,249 before -> 336,547 after.

### 2. Inconsistent City Spellings
- **What it is**: 13 raw city variants (mixed case, trailing spaces, and aliases such as `Bombay`, `Bangalore`, `BLR`, `Gurgaon`, `Hyd`) representing 4 cities.
- **Rows affected**: 102,359 raw rows with non-canonical city strings.
- **Fix**: `CASE LOWER(TRIM(city))` mapping all 13 variants to `Bengaluru`, `Mumbai`, `Gurugram`, and `Hyderabad`.
- **Why that fix**: Prevents splitting GMV, order counts, and night store cost allocation across spelling variants (0 unmapped rows remain: `unmapped_city = 0`).
- **Row counts**: 340,249 before (13 variants) -> 340,249 after (4 canonical cities).

### 3. Mixed UTC and IST Timestamps
- **What it is**: `legacy_pos` orders are stamped in UTC (ending with `Z`), while app orders are stamped in IST.
- **Rows affected**: 102,224 raw rows in UTC. Converting UTC to IST (+330 minutes) changes the day/night band for 17,710 rows and changes the calendar date for 10,423 rows.
- **Fix**: Convert `created_at LIKE '%Z'` timestamps with `datetime(..., '+330 minutes')` into `created_ist`.
- **Why that fix**: Night band (`00:00–03:59 IST`), launch cutoff (`2026-09-28 00:00:00 IST`), and deduplication all require a single consistent IST timeline.
- **Row counts**: 340,249 before -> 340,249 after (all rows in IST).

### 4. Test Orders
- **What it is**: Internal/QA test orders flagged with `is_test != 'False'`.
- **Rows affected**: 900 deduplicated rows.
- **Fix**: Filter `WHERE is_test = 'False'` in `no_test`.
- **Why that fix**: Test orders are not real customer demand and would distort GMV, repeat rate, and unit economics.
- **Row counts**: 336,547 before -> 335,647 after.

### 5. Refunds as Separate Negative Rows
- **What it is**: Refunds are recorded as separate rows with `status = 'REFUNDED'`, negative `gmv`, and an `-R` suffix on `order_id`.
- **Rows affected**: 10,005 refund rows.
- **Fix**: Aggregate `-SUM(gmv)` by `REPLACE(order_id, '-R', '')`, left-join onto parent orders, and exclude `status = 'REFUNDED'` rows in `orders_clean`.
- **Why that fix**: Produces one row per order and ensures every refund inherits its parent order's city, date, and day/night band.
- **Row counts**: 335,647 before -> 325,642 after.

## Scope & Interpretation Caveats

- **Cancelled orders excluded**: 8,661 cancelled orders in `orders_clean` are excluded from `econ` (325,642 -> 316,981 delivered orders) because all business answers are defined on delivered orders only.
- **On-time % is not like-for-like**: Night orders are promised **15 minutes** (80.31% on-time) whereas day orders are promised **10 minutes** (66.58% on-time).

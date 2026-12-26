---
title: "Zippto Night Owl: analysis report"
---

**Question:** do midnight-to-4 AM deliveries (launched 28 Sep 2026, week 9) burn cash, or build a habit? **Data:** ~340k raw order rows, 16 weeks, 4 cities, 42,000 customers. Amounts are INR. "Since launch" = 28 Sep to 22 Nov 2026 (8 weeks, 56 nights).

## Bottom line

* **The CFO is right that nights lose money, but the cause is fixed store cost, not unit economics.** Night contribution margin is **-INR 21.52 per order** (-INR 0.63M over 8 weeks) versus +97.17 for day. A night order earns +48.71 *before* store cost; the INR 70.23 per order of store cost sinks it because stores average 33 night orders a night against about 47 needed.
* **Growth's habit story is not supported.** Night customers' day ordering is flat (-0.4% vs +1.1% for others). Night-customer retention is flat at about 32% per week (a habit would climb). The free-delivery lift decays from **+37% in week 1 to 0% in week 8**.
* **Free delivery loses money everywhere.** It lifts night orders per user +14.9% (95% CI 10.2% to 20.0%) but cuts night margin per assigned user by **INR 12.48 (-31%)**, and the margin loss is negative in all 10 city/tenure/frequency segments tested. Break-even needs a +66% lift.
* **Night service is slower, not faster.** The headline 80% on-time (night) vs 67% (day) is misleading: night promises 15 minutes, day 10. Actual delivery averages 12.5 vs 9.1 minutes, and only 28% of night orders arrive within 10 minutes.
* **Recommendation:** end free delivery (restore the INR 25 fee), pause Gurugram and Hyderabad, keep Bengaluru, and pilot a 2-hour window (00:00-02:00) in Bengaluru and Mumbai. Night contribution moves from **-INR 631k to about +INR 75-83k per 8 weeks**, and up to **+INR 284k** if a shorter window cuts store cost in proportion (to be confirmed with operations).

## M1. Data quality (counts before and after)

| # | Issue | Rows affected | Rows after | Fix |
|---|---|---:|---:|---|
| 0 | Raw rows | 340,249 | 340,249 | -- |
| 1 | UTC timestamps (`...Z`, all `legacy_pos`) mixed with IST (`app`) | **102,224** | 340,249 | Shifted +05:30 before assigning night/day |
| 2 | City spellings (13 variants of 4 cities: BLR, Bangalore, Bombay, Gurgaon, Hyd, lower-case...) | 102,359 | 340,249 | City taken from `stores.csv` via `store_id` |
| 3 | Duplicate order rows (same `order_id`; identical after timezone fix) | **3,702** | 336,547 | Kept one row per order |
| 4 | Test orders (`is_test`, customer `C_TEST_QA`, GMV = 1) | 917 raw / 900 after dedupe | 335,647 | Removed |
| 5 | Refunds stored as negative rows (`<id>-R`, status REFUNDED) | 10,128 raw / 10,005 after | 325,642 | Linked to the original order; not counted as orders; reduce net GMV |
| 6 | Cancelled orders | 8,793 raw / 8,661 after | 316,981 | Excluded |
| 7 | **Clean delivered orders** | | **316,981** | |

**Why the traps matter**

* *UTC vs IST at midnight.* Ignoring timezones puts 12,164 of 173,726 post-launch orders in the wrong band (7%): night orders understated by 5,506 (-19%) and 3,329 day orders mislabelled as night.
* *Duplicates are only visible after the timezone fix.* Most pairs are one UTC `legacy_pos` row and one IST `app` row of the same order. A plain full-row `drop_duplicates()` removes only 1,133 rows and leaves 2,569 duplicates.
* *Refunds* are attributed to the original order's band, city and week (the refund row is always stamped exactly 6 hours later, which can cross midnight). 9,939 refunds are partial and 66 are full.

**Extra checks that found nothing to fix** (so the list above is complete):

| Check | Result |
|---|---|
| Nulls | Only `promo_code` (no promo) and `delivered_minutes` (all on cancelled and refund rows) |
| Referential integrity | Every customer, store and rider exists; 0 rider/store city mismatches; customer city = order city on all orders; 0 orders before signup |
| Order ID format | All match `O#######` / `T#######` / `...-R` |
| GMV outliers | None at or below 0; 12 orders above INR 3,000 (max 4,088), plausible baskets, kept |
| Discounts | None exceed GMV; every discount has a promo and every promo has a discount (SAVE15 day only, NIGHT15 night only) |
| Delivery times | 4 to 27 minutes, none negative or implausible |
| Night orders | All at night-enabled stores; none before launch |
| Experiment | 42,000 users, no duplicate assignments; 1,666 assigned users never ordered (kept in the denominator) |

## M2. Unit economics

Net revenue = 22% x (GMV - discount) + delivery fee. Costs: rider cost by hour (INR 58 at 00-04, 42 for 04-06 and 22-24, 34 otherwise), packaging INR 7, night store cost INR 2,300 per night-enabled store per night (16 stores x 56 nights = INR 2.06M), allocated across each store-week's night orders so **empty store-nights stay in the cost base**.

| Hour band (IST) | Orders | Net revenue | Rider | Packaging | Night store | **CM / order** |
|---|---:|---:|---:|---:|---:|---:|
| Night 00-04 | 29,343 | 113.71 | 58.00 | 7.00 | 70.23 | **-21.52** |
| Day 06-22 | 129,727 | 138.98 | 34.00 | 7.00 | 0 | **97.98** |
| Late 22-24 | 14,656 | 139.02 | 42.00 | 7.00 | 0 | **90.02** |

(No orders are placed 04:00-06:00. "Day" in Q6 uses all non-night orders: +97.17.)

| City | Night orders | CM / night order | Total CM | Orders / store-night | Break-even |
|---|---:|---:|---:|---:|---:|
| Bengaluru | 10,070 | -1.77 | -17.8k | 45.0 | 46.6 |
| Mumbai | 8,973 | -9.41 | -84.4k | 40.1 | 47.9 |
| Gurugram | 5,239 | -50.65 | -265.4k | 23.4 | 48.2 |
| Hyderabad | 5,061 | -52.14 | -263.9k | 22.6 | 46.3 |

**Are night orders margin-positive?** Not after store cost (-21.52); yes before it (+48.71). The problem is utilisation. Night demand is also front-loaded: hours 0 and 1 carry 72% of orders.

**Sensitivity.** If refunds are fully absorbed as a cost, night CM is -34.44 (day 86.76); the conclusion does not change. Night refund rate is 2.72% of GMV vs 1.81% (4.6% vs 3.0% of orders).

![](outputs/chart_city_night_cm.png)

## M3. The 12 questions

Queries are in `sql/02_answers.sql` (DuckDB). Every headline answer was re-computed independently in pandas (`analysis/verify_pandas.py`) and matched.

| # | Answer | Query (abridged) |
|---|---|---|
| 1 | **316,981** delivered orders | `SELECT count(*) FROM orders_final` |
| 2 | Net GMV since launch: **1. Bengaluru 32,123,772; 2. Mumbai 29,164,027; 3. Gurugram 17,017,373; 4. Hyderabad 16,815,853** | `sum(gmv-refund_gmv) ... GROUP BY city ORDER BY 2 DESC` |
| 3 | **16.89%** night share (29,343 of 173,726) | `count(*) FILTER (WHERE is_night)/count(*)` |
| 4 | AOV: night **475.08**, day **575.30** | `avg(gmv) ... GROUP BY is_night` |
| 5 | On-time: night **80.31%**, day **66.58%** (see note) | `avg((delivered_minutes <= promised_minutes)::INT)` |
| 6 | CM / order: night **-21.52**, day **+97.17** | `avg(net_revenue - rider - packaging - night_store_cost)` |
| 7 | **Hyderabad**, -52.14 per night order | CM per night order by city |
| 8 | **85.72%** (7,687 of 8,968 night customers placed 2+ night orders) | per-customer night order counts |
| 9 | Refund rate: night **2.72%**, day **1.81%** | `sum(refund_gmv)/sum(gmv)` |
| 10 | **3,702** duplicate rows removed | `dq_log` step 3 |
| 11 | **102,224** raw rows in UTC | `count(*) WHERE created_at LIKE '%Z'` |
| 12 | Night orders per assigned user: free delivery **0.7467** (15,754 / 21,098), control **0.6501** (13,589 / 20,902); lift **+14.85%** | orders by group / users by group |

**Judgment calls and how much they matter**

* *Q5:* the answer follows the definition (against the promise). Night promises 15 min and day 10, so on-time % flatters night. Average delivery is 12.5 vs 9.1 min; within 10 minutes: night 28.4%, day 66.6%; within 15 minutes: night 80.3%, day 96.8%.
* *Q2:* attributing refunds by the refund row's own timestamp instead of the original order's changes city totals by under INR 4k; ranking unchanged.
* *Q7:* Hyderabad (-52.14) vs Gurugram (-50.65) is effectively a tie: bootstrap difference -1.46 (95% CI -3.44 to +0.59), 92% probability Hyderabad is worse.
* *Q8:* 85.72% counts night orders only. Counting all orders of night customers gives 97.97%.
* *Q6:* margin follows the cost-sheet formula, so refunds are not deducted (sensitivity above).

## M4. Experiment: free night delivery vs control

**Randomisation check.** Group sizes 21,098 vs 20,902 (SRM test p = 0.34). City mix p = 0.49. Pre-launch orders per user 3.41 vs 3.41 (p = 0.83); pre-launch AOV 575.7 vs 578.5 (p = 0.13). Signup tenure differs by about 3 days (p = 0.009), the one flag among five checks; adjusting for tenure, pre-orders and city leaves the lift unchanged (+0.0968 vs +0.0966 orders per user).

**Results since launch** (all 42,000 assigned users in the denominator; 95% CI):

| Metric | Free delivery | Control | Difference (95% CI) | p |
|---|---:|---:|---|---:|
| Night conversion (>=1 night order) | 21.53% | 21.18% | +0.35 pp (-0.43 to +1.14) | 0.38 |
| Night orders per assigned user | 0.7467 | 0.6501 | +0.097 (0.067 to 0.126); **lift +14.9% (10.2% to 20.0%)** | <0.001 |
| Orders per night customer | 3.47 | 3.07 | +13.0% | <0.001 |
| Night repeat rate | 88.1% | 83.3% | +4.9 pp | <0.001 |
| Night AOV | 475.54 | 474.54 | +0.99 (-4.31 to +5.87) | 0.71 |
| Day orders per user (cannibalisation) | 3.454 | 3.421 | +0.9% (-0.8% to +2.7%) | 0.28 |
| **Night variable margin per assigned user** | 27.82 | 40.30 | **-12.48 (-14.16 to -10.80); -31%** | <0.001 |
| Variable margin per night order | 37.26 | 61.99 | -24.73 | |

Free delivery does not recruit new night customers (conversion is flat). It makes existing night customers order more, but each order earns INR 25 less. Rolled out to everyone, night CM would move from about -INR 368k (everyone pays the fee) to -INR 892k (everyone free) per 8 weeks; the scenario table below uses a slightly different method on all orders (-INR 364k).

**Novelty effect: yes.** Weekly lift in night orders per user:

| Week since launch | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Lift | +36.6% | +27.2% | +12.0% | +14.4% | +10.2% | +12.5% | +7.5% | **0.0%** |

The lift falls about 4.3 points per week (p = 0.002); weeks 1-4 average +22.6% vs +7.5% in weeks 5-8. Week 8 is statistically zero (CI -7.5% to +7.4%).

![](outputs/chart_weekly_lift.png)

**Could the result be wrong? What was checked, and what remains.**

| Concern | What I did | Verdict |
|---|---|---|
| Wrong p-value assumptions | Permutation test (5,000 shuffles) | p = 0.0002, same conclusion as the t-test |
| Imbalanced groups | Covariate-adjusted regression; CUPED with pre-launch orders | Same estimate (+0.0966); CUPED gives no variance reduction because pre-launch orders do not predict night ordering |
| Underpowered | Power analysis: with 21k users per arm the minimum detectable lift is 6.5% (80% power); power to detect the observed lift is ~100% | Total-period result is well powered |
| Late weeks too noisy | Weekly minimum detectable lift is about 11% | **Real limit:** weeks 7-8 cannot rule out a small positive lift, but the downward trend is significant (p = 0.002) |
| One group driving it | Lift and margin effect by city, tenure third and pre-launch frequency | Margin loss is negative in all 10 segments (CI upper bounds all below 0); lifts range +8% to +22% |
| Cannibalising day orders | Day orders per user compared across groups | No difference (+0.9%, n.s.) |
| Only 8 weeks | Not fixable with this data | Long-run retention and brand effects are not measured |

## M5. Dashboard

`app.py` (Streamlit): KPIs for orders, GMV, AOV, margin per order, repeat rate, on-time % and average delivery minutes, filtered by city, hour band, week, experiment group and promo. Tabs: Trend, Unit economics (margin build-up, promo, city x band), Drill-down (city to store to hour, CSV download), Experiment (live lift, margin and break-even with CIs, weekly lift, segment table), Scenarios (what-if by city and window), Retention, Data quality. The dashboard's totals match this report. Run with `streamlit run app.py`.

## Bonus analyses

**1. Decision scenarios** (fee restored to INR 25; volumes at control-group level, so about 5-7% below today; shortened windows assume demand outside the window is lost):

| Scenario | Night CM per 8 weeks |
|---|---:|
| A. Status quo (free delivery, 4 hours, 4 cities) | -631k |
| B. Restore INR 25 fee, all cities | -364k |
| C. B + pause Gurugram and Hyderabad | +75k |
| D. B, Bengaluru only | +83k |
| E. D with 2-hour window, store cost **fixed** | -85k |
| F. D with 2-hour window, store cost **proportional to hours** | +172k |
| G. C with 2-hour window, store cost proportional to hours | **+284k** |

Whether a shorter window lowers the INR 2,300 store cost is not in the data, so the window result is a hypothesis to verify, not a certainty. Gurugram and Hyderabad stay negative at every window length except a 1-hour window, where they roughly break even.

![](outputs/chart_scenarios.png)

**2. Habit test (retention).** Of customers with a night order, about 32% order at night in any given later week, flat from week 1 to week 7. The free-delivery edge (about +4 points early) is gone by week 6-7. A habit would rise; this does not.

![](outputs/chart_retention.png)

**3. Promo.** NIGHT15 is used on 18% of night orders (about INR 60 discount each), costs about INR 70k over 8 weeks and cuts margin per order from 51.21 to 37.41, with no gain in basket size (472 vs 476). Promos are not randomised, so incrementality cannot be tested here; it is a candidate for a controlled test.

**4. Service quality.** Night orders are slower (12.5 vs 9.1 min); see Q5.

## M6. CFO memo

The one-page memo to the CFO is included here in full (it is also available as a separate file, `docs/CFO_memo.pdf`).

<div style="page-break-before: always"></div>

### CFO memo: Night deliveries (Zippto Night Owl)

**To:** CFO  **Cc:** Growth  **Date:** 21 Dec 2026  **Data:** 8 weeks since launch, 173,726 delivered orders (29,343 at night), 42,000-user experiment

#### Decision
**End free night delivery now (restore the INR 25 fee), pause night service in Gurugram and Hyderabad, keep Bengaluru, and pilot a 2-hour window (00:00-02:00) in Bengaluru and Mumbai.** Night contribution moves from **-INR 631k to about +INR 75-83k** per 8 weeks, and up to +INR 284k if a shorter window cuts store cost in proportion. The CFO is right that nights burn cash (-INR 21.52 per order vs +97.17 for day); the habit case is not supported.

#### Three pieces of evidence
1. **The loss is a utilisation problem.** A night order earns **+48.71 before store cost**; the INR 2,300 store cost per night adds INR 70.23 per order. Stores need about 47 orders a night to break even: Bengaluru has 45 (CM -1.77), Mumbai 40 (-9.41), Gurugram 23 (-50.65), Hyderabad 23 (-52.14).
2. **Free delivery destroys value.** In the randomised test (balanced groups, p = 0.34) it lifted night orders per user +14.9% (95% CI 10.2% to 20.0%) but cut night margin per assigned user by **INR 12.48 (-31%)**, in every city and customer segment. It won no new customers (conversion +0.35 pp, n.s.). Break-even needed a +66% lift.
3. **No habit, and the lift is a novelty.** The lift fell from +37% in week 1 to 0% in week 8. Night-customer retention is flat at about 32% a week, and their day orders are unchanged (-0.4% vs +1.1%).

#### Risks
* **Volume may fall when the fee returns.** Scenarios use control-group volumes (5-7% below today). Bengaluru's margin is thin (about INR 10k a week); Mumbai is at break-even at 4 hours.
* **The shorter-window gain is unproven.** It holds only if store cost falls with hours; if the INR 2,300 is fixed per night, a 2-hour window loses money (Bengaluru -INR 85k). Confirm with operations first.
* **Service is slower at night:** 12.5 vs 9.1 minutes average, and only 28% of night orders arrive within 10 minutes (the 80% "on-time" figure uses a 15-minute promise). Refund rate is also higher (2.72% vs 1.81% of GMV).
* **Not measured:** beyond 8 weeks, long-run retention and brand effects; the NIGHT15 promo (about INR 70k, no basket lift) should be tested before cutting. Refunds are outside the cost-sheet margin (absorbed in full, night CM is -34.44 per order).

<div style="page-break-after: always"></div>


## M7. AI judgment

*Written from this session's work. Edit it to match your own experience before you submit.*

**Where AI helped.** Profiling the messy data (it spotted the UTC/IST split by comparing timestamp formats with `source_system`); drafting the DuckDB cleaning SQL and the experiment code (bootstrap CIs, permutation test, weekly lift); building charts and the dashboard; drafting the memo.

**How it was checked.**

1. Every headline answer was re-computed in a separate pandas script that shares no code with the SQL, with assertions.
2. Reconciliation checks: every refund row links to a delivered order; duplicate pairs are identical after the timezone fix; allocated store cost sums exactly to 16 x 56 x 2,300 = INR 2,060,800; dashboard figures match the report.
3. Cleaning decisions were tested by measuring the naive alternative (12,164 misclassified orders; 2,569 duplicates left by a plain dedupe).
4. The experiment was verified three ways (parametric tests, bootstrap and permutation) plus an adjusted regression.

**One place AI was wrong.** In the first draft of the memo and report, the AI read the night on-time figure (80.3% vs 66.6% for day) as night operations beating day operations ("operationally strong") and used it as a point in favour of night service. It took a second data scan to see the mistake: cross-tabbing `promised_minutes` by hour band showed that **night orders promise 15 minutes and day orders 10**. Measured on actual delivery time, night is slower (12.5 vs 9.1 min), and at the same 10-minute bar only 28% of night orders qualify. The statement was removed and replaced with the correct reading. The AI also gave slightly different scenario figures at different stages (about +69-75k, later +75-83k) because its first pass used control-group margins only; the final scenario engine applies one consistent method to all orders and is the source of the numbers above.

**Remaining limits.** Treatment of refunds and the allocation of store cost are judgment calls (both shown with sensitivity); scenarios assume control-group volumes; and the shortened-window result depends on an unverified store-cost assumption.

## Walkthrough notes

* **A cleaning decision:** duplicates only match after converting UTC rows to IST, so dedupe on `order_id` after the timezone fix (3,702 rows). A full-row dedupe removes only 1,133 and leaves 2,569.
* **How margin was computed:** net revenue = 22% x (GMV - discount) + fee; minus rider cost by order hour, INR 7 packaging, and INR 2,300 per night store per night, spread over each store-week's night orders so empty store-nights are included. Night: 113.71 - 58 - 7 - 70.23 = -21.52.
* **Could the experiment be wrong?** Randomisation checked (one small tenure imbalance, adjusted for); effect tested three ways; effect holds in every segment; the real limits are 8 weeks of data, low power in the last weeks, and no measure of long-run retention.

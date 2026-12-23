# Lens Blank Inventory Planner

**How much stock of each lens blank should a lens plant keep?** This project sets a reorder point and safety stock for each of 120 lens blanks. It then replays 91 unseen days to compare that plan with a common flat rule: "reorder at 30 days of stock, fill up to 45, for every blank".

> All data is **simulated**: no company's real figures are used. The demand, costs and lead times are made up to look like a lens plant's, so the method can be shown end to end.

![Animated stock level of one imported blank under both rules](assets/demo.gif)

## The answer

| Rule, tested on 91 unseen days | Demand value served from stock | Value missed | Average stock | Blanks that ran out |
|---|---|---|---|---|
| Current: 30-45 days for every blank | 96.7% | Rs 7.5 lakh | Rs 58.5 lakh | 33 of 120 |
| **Planned by class (A 95%, B 97%, C 99%)** | **99.1%** | **Rs 2.1 lakh** | **Rs 53.2 lakh** | **19 of 120** |

- **The plan serves more and holds 9% less stock.** At a 25% yearly holding cost, the lower stock saves about Rs 1.3 lakh a year, and the value of demand that found an empty shelf falls from Rs 7.5 lakh to Rs 2.1 lakh in one quarter.
- **The flat rule gets both ends wrong.** CR-39 blanks arrive in about 5 days, yet the flat rule keeps a month of them: Rs 15.0 lakh, against Rs 6.4 lakh under the plan. High-index 1.74 blanks take about 28 days to arrive, so a 30-day reorder point leaves almost no buffer. Only 90.6% of their demand was served, against 99.2% under the plan.
- **A few blanks carry most of the money.** 44 of 120 blanks (37%) make up 80% of the yearly value used. These are the A class, and they get the closest watch.

## Charts

**1. Which blanks matter most (ABC)**

![ABC curve](assets/1_abc.png)

**2. Where the flat rule goes wrong, by material**

![Policy by material](assets/2_policy.png)

The plan lets the unit service of cheap CR-39 and polycarbonate blanks fall slightly (to 98-99%). In return, it holds far less of them and moves that money into the slow, expensive high-index blanks.

**3. Stock against service**

![Trade-off](assets/3_tradeoff.png)

The blue line gives every blank the same target, from low to high. The flat rule (orange) sits well below the line: at the same stock value, the planned rule serves about 99.6% of demand value instead of 96.7%.

## How it works

1. **Data (simulated):** 120 lens blanks, from 4 materials × 3 coatings × 10 power ranges. Each blank has a year of daily demand (lumpy, with a weekday pattern and slow growth), a unit cost (Rs 90 to Rs 1,650) and a supplier lead time (5 to 28 days on average, varying ±25%).
2. **SQL** ([queries.sql](queries.sql)) runs in SQLite:
   - an ABC class for every blank, from a running total with window functions;
   - average demand, spread and share of zero days for every blank;
   - the weekday pattern (busiest day 1.08× the average, quietest 0.92×).
3. **Plan:** for every blank, the code computes the following:
   - safety stock = z × √(lead time × daily spread² + daily demand² × lead-time spread²);
   - reorder point = demand over the lead time + safety stock;
   - order quantity = economic order quantity (Rs 250 per order line, 25% yearly holding cost), at least one week of demand.
4. **Test:** both rules replay the same 91 unseen days with daily review and random lead times. Demand that finds no stock counts as missed.

## Excel planner

`results/lens_inventory_plan.xlsx` is a working planning tool with live formulas:

- **Reorder plan:** the yellow cells are the inputs (service target by class, order cost, holding cost, lead times). Change one and every safety stock, reorder point and order quantity recalculates. The z value uses `NORM.S.INV`.
- **Policy test:** the tested results above.
- **Dashboard:** the tested headline, a formula estimate that follows the inputs, and stock by material, with a chart.

## Files

| File | What it is |
|---|---|
| `run.py` | Builds the data, runs the SQL, plans, tests both rules, and draws the charts |
| `queries.sql` | The ABC, variability and weekday queries |
| `workbook.py` | Builds the Excel planner |
| `test_project.py` | 9 checks, listed below |
| `results/reorder_plan.csv` | The reorder point and order-up-to level for every blank |
| `results/policy_comparison.csv`, `policy_by_material.csv`, `service_tradeoff.csv`, `metrics.json` | Results |

## Checks

`python test_project.py` runs 9 checks:

- The SQL running totals match the same sums in pandas.
- The ABC cut-offs are right.
- No more units are served than demanded, and stock never goes negative.
- The reorder point matches the formula worked by hand.
- More safety stock gives more service.
- The flat rule serves long-lead blanks worse than short-lead ones.
- The headline results hold.
- The workbook contains live formulas.

## Limits

- **Simulated data.** Real numbers would differ. The method is what carries over.
- **One plant, one stock point.** Real lens plants also share stock across plants and labs, and some blanks can be swapped for close powers. Neither is modelled.
- **One quarter of testing.** The trade-off line wobbles because a single 91-day replay is noisy. A longer test or several replays would smooth it.
- **Missed demand is counted, not followed.** Missed orders are not tracked to a rush order or a lost sale.

## Run it

```
pip install -r requirements.txt
python run.py
python test_project.py
```

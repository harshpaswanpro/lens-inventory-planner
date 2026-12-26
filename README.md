# Order or wait?

A lens plant keeps 120 kinds of lens blanks. How much of each one should be on the shelf?

**Short answer: set the level for each lens from its sales and its delivery time. This served 99.1% of sales value instead of 96.7%, with 9% less stock, on 91 days the plan had never seen.**

**[▶ Check the lenses](https://harshpaswanpro.github.io/lens-inventory-planner/)** · **[See all my projects](https://harshpaswanpro.github.io/)**

[![A beam of light goes through a wheel of lenses to an eye chart](assets/lab.jpg)](https://harshpaswanpro.github.io/lens-inventory-planner/)

Six lenses wait for your decision: order now, or wait? When you are right, the eye chart turns sharp.

> Sales, prices and delivery times are **simulated**.

## What I found

| Rule | Value served | Missed sales | Average stock | Lenses that ran out |
|---|---|---|---|---|
| Order at 30 days, fill to 45, for every lens | 96.7% | ₹7.5 lakh | ₹58.5 lakh | 33 of 120 |
| **A level for each lens** | **99.1%** | **₹2.1 lakh** | **₹53.2 lakh** | **19 of 120** |

- **The simple rule is wrong at both ends.** Plastic CR-39 blanks arrive in 5 days, so their stock could fall from ₹15.0 to ₹6.4 lakh. High-index 1.74 blanks take 28 days, and only 91% of their demand was served. The plan reached 99%.
- **Few lenses matter most.** 44 of the 120 bring 80% of the value. They get the most careful spare.



## How it is built

| Path | What it does |
|---|---|
| `run.py` | Makes the sales, sorts lenses into classes, sets the levels, replays 91 days |
| `queries.sql` | Classes and stock checks in SQL |
| `results/lens_inventory_plan.xlsx` | The plan as a workbook |
| `results/reorder_plan.csv` | The level for each lens, used in the game |
| `web/` | The 3D optics lab, written with three.js |

```
pip install -r requirements.txt
python run.py && python test_project.py
npm install && npm run build
```

## Be careful

- The simulated sales are quite regular. Seasons, offers and new products would need more care.
- A sale that finds no stock counts as lost here. In real life some customers wait.

By Harsh Paswan.

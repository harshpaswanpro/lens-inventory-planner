"""How much stock of each lens blank should a lens plant keep? Reorder points and safety stock per blank, tested against a flat days-of-cover rule."""
import re
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from style import BLUE, INK, MUTED, ORANGE, RESULTS, SECONDARY, plt, save, save_gif, save_metrics
from workbook import build_workbook

HISTORY, TEST = 365, 91
ORDER_COST, HOLDING = 250, .25           # Rs per purchase order; holding cost per year as a share of blank cost
COVER_REORDER, COVER_UPTO = 30, 45       # the current rule: reorder at 30 days of average demand, fill up to 45
SERVICE = {"A": .95, "B": .97, "C": .99}  # planned target chance of not running out while an order is on the way
# material: unit cost (Rs), average lead time (days), demand scale
MATERIALS = {"CR-39 1.50": (90, 5, 1.0), "Polycarbonate 1.59": (180, 10, .7), "High-index 1.67": (420, 21, .35), "High-index 1.74": (750, 28, .12)}
COATINGS = {"Anti-glare": (1.0, 1.0), "Blue-cut": (1.3, 1.1), "Photochromic": (2.2, .35)}
POWERS = ["-0.25 to -1.00", "-1.25 to -2.00", "-2.25 to -3.00", "-3.25 to -4.00", "-4.25 to -6.00",
          "-6.25 to -8.00", "+0.25 to +1.00", "+1.25 to +2.00", "+2.25 to +4.00", "Plano"]
POWER_SHARE = np.array([1.6, 1.8, 1.4, 1.0, .8, .3, .7, .6, .35, .5])
WEEKDAY = np.array([.95, .92, .94, .98, 1.04, 1.12, 1.05])   # Monday first; never shown to the planner, only found from data


def make_skus():
    rows = []
    codes = dict(zip(MATERIALS, ["CR", "PC", "HI67", "HI74"]))
    for mat, (cost, lead, ms) in MATERIALS.items():
        for coat, (cm, cs) in COATINGS.items():
            for k, (power, ps) in enumerate(zip(POWERS, POWER_SHARE)):
                rows.append((f"{codes[mat]}-{coat[:2].upper()}-{k:02d}", mat, coat, power, round(cost * cm), lead, 9.0 * ms * cs * ps))
    return pd.DataFrame(rows, columns=["sku", "material", "coating", "power", "unit_cost", "lead_mean", "base_rate"])


def make_demand(skus, seed=11):
    """Daily demand for every blank: weekday pattern, slow growth, and lumpy orders (negative binomial)."""
    rng = np.random.default_rng(seed)
    days = np.arange(HISTORY + TEST)
    level = skus.base_rate.values[None, :] * rng.lognormal(0, 1.0, len(skus))[None, :]
    mean = level * WEEKDAY[days % 7][:, None] * (1 + .0006 * days)[:, None]
    shape = 1.5
    qty = rng.negative_binomial(shape, shape / (shape + mean))
    return qty


def query(skus, history):
    long = pd.DataFrame({"day": np.repeat(np.arange(HISTORY), len(skus)), "sku": np.tile(skus.sku.values, HISTORY), "qty": history.ravel()})
    text = (Path(__file__).parent / "queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"-- name: (\w+)\n", text)[1:]
    with sqlite3.connect(":memory:") as con:
        skus.to_sql("skus", con, index=False)
        long.to_sql("demand", con, index=False)
        return {name: pd.read_sql(sql, con) for name, sql in zip(parts[::2], parts[1::2])}


def plan(skus, z=None, cover=None):
    """Reorder point and order-up-to level per blank. z: dict by class or one number; cover: use the flat days-of-cover rule."""
    mu, sd, lead, cost = skus["mean"].values, skus["sd"].values, skus.lead_mean.values, skus.unit_cost.values
    if cover:
        return mu * cover[0], mu * cover[1]
    zs = skus.abc.map(z).values if isinstance(z, dict) else np.full(len(skus), z)
    lead_sd = .25 * lead
    safety = zs * np.sqrt(lead * sd ** 2 + mu ** 2 * lead_sd ** 2)
    rop = mu * lead + safety
    eoq = np.sqrt(2 * mu * 365 * ORDER_COST / (HOLDING * cost))
    return rop, rop + np.maximum(eoq, mu * 7)


def simulate(skus, demand, rop, upto, seed=5):
    """Daily review: if stock on hand plus on order is at or below the reorder point, order up to the target.
    Orders arrive after a random lead time; demand that finds no stock is not served from this plant."""
    rng = np.random.default_rng(seed)
    n = len(skus)
    days = len(demand)
    lead_mean = skus.lead_mean.values
    on_hand = np.ceil(upto).astype(float)
    arrivals = np.zeros((days + 200, n))
    served = np.zeros((days, n))
    stock = np.zeros((days, n))
    orders = np.zeros(n)
    for t in range(days):
        on_hand += arrivals[t]
        served[t] = np.minimum(on_hand, demand[t])
        on_hand -= served[t]
        stock[t] = on_hand
        position = on_hand + arrivals[t + 1:].sum(0)
        need = position <= rop
        if need.any():
            qty = np.ceil(upto - position)[need]
            lt = np.maximum(2, np.round(lead_mean[need] * rng.lognormal(0, .25, need.sum()))).astype(int)
            arrivals[t + lt, np.flatnonzero(need)] += qty
            orders[need] += 1
    return served, stock, orders


def score(skus, demand, served, stock, orders):
    cost = skus.unit_cost.values
    out = skus[["sku", "material", "abc"]].copy()
    out["demand"], out["served"] = demand.sum(0), served.sum(0)
    out["demand_value"], out["served_value"] = out.demand * cost, out.served * cost
    out["stockout_days"] = (served < demand).sum(0)
    out["avg_stock_value"] = (stock * cost).mean(0)
    out["orders"] = orders
    return out


def summary(s):
    return pd.Series({"fill_rate": s.served.sum() / s.demand.sum(), "value_fill": s.served_value.sum() / s.demand_value.sum(),
                      "missed_value": s.demand_value.sum() - s.served_value.sum(), "stock_value": s.avg_stock_value.sum(),
                      "skus_short": int((s.stockout_days > 0).sum()), "stockout_days": int(s.stockout_days.sum()), "orders": int(s.orders.sum())})


def main():
    skus = make_skus()
    demand = make_demand(skus)
    hist, test = demand[:HISTORY], demand[HISTORY:]
    q = query(skus, hist)
    skus = skus.merge(q["abc"][["sku", "abc", "value", "running_share", "position"]]).merge(q["variability"][["sku", "mean", "sd", "cv", "zero_days_pct"]])
    recent = hist[-90:]
    skus["mean"], skus["sd"] = recent.mean(0), recent.std(0)          # plan on the last 90 days, the way a planner would

    factor = q["weekday"].set_index("weekday").factor.reindex(range(7)).values

    policies = {"Current rule (30-45 days for every blank)": plan(skus, cover=(COVER_REORDER, COVER_UPTO)),
                "Planned, 97% for every blank": plan(skus, z=1.88),
                "Planned by class (A 95%, B 97%, C 99%)": plan(skus, z={k: {.95: 1.645, .97: 1.881, .99: 2.326}[v] for k, v in SERVICE.items()})}
    results, sims = {}, {}
    for name, (rop, upto) in policies.items():
        served, stock, orders = simulate(skus, test, rop, upto)
        sims[name] = (served, stock)
        results[name] = score(skus, test, served, stock, orders)
    table = pd.DataFrame({k: summary(v) for k, v in results.items()}).T
    cur, by_class = table.iloc[0], table.iloc[2]
    names = list(policies)

    curve = []
    for z in np.arange(.8, 2.81, .2):
        rop, upto = plan(skus, z=z)
        sv, st, od = simulate(skus, test, rop, upto)
        curve.append((z, *summary(score(skus, test, sv, st, od))[["value_fill", "stock_value"]]))
    curve = pd.DataFrame(curve, columns=["z", "value_fill", "stock_value"])

    by_mat = pd.concat({k: v.groupby("material").apply(lambda g: pd.Series({"fill_rate": g.served.sum() / g.demand.sum(), "stock_value": g.avg_stock_value.sum()}))
                        for k, v in results.items()}, names=["policy"]).reset_index()

    # 1. ABC
    fig, ax = plt.subplots(figsize=(8, 3.8))
    s = q["abc"]
    share = 100 * s.running_share
    n_a = int((s.abc == "A").sum())
    for cls, color in (("A", BLUE), ("B", "#7fb2ec"), ("C", MUTED)):
        part = s[s.abc == cls]
        ax.fill_between(part.position, 0, 100 * part.running_share, color=color, alpha=.35, lw=0)
        ax.text(part.position.mean(), 8, f"{cls}: {len(part)} blanks", ha="center", color=INK, fontsize=9)
    ax.plot(s.position, share, color=BLUE)
    ax.axhline(80, color=SECONDARY, lw=.8, ls=":")
    ax.set(xlim=(1, len(s)), ylim=(0, 102), xlabel="Lens blanks, highest yearly value first", ylabel="Share of yearly value (%)")
    ax.set_title(f"{n_a} of {len(s)} blanks ({100 * n_a / len(s):.0f}%) make up 80% of the value used in a year")
    save(fig, "1_abc.png")

    # 2. Policy by material
    mats = list(MATERIALS)
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 3.8), sharey=True)
    y = np.arange(len(mats))
    for ax, col, title, f in ((axes[0], "fill_rate", "Orders served from stock", lambda v: f"{100 * v:.1f}%"),
                              (axes[1], "stock_value", "Average stock value (Rs lakh)", lambda v: f"{v / 1e5:.1f}")):
        for k, (pol, color) in enumerate(((names[0], MUTED), (names[2], BLUE))):
            vals = by_mat[by_mat.policy == pol].set_index("material").loc[mats, col]
            bars = ax.barh(y + (.2 if k == 0 else -.2), vals, .38, color=color, label="Current rule" if k == 0 else "Planned by class")
            ax.bar_label(bars, [f(v) for v in vals], padding=3, fontsize=8.5, color=INK)
        ax.set_title(title, fontsize=11)
        ax.grid(axis="y", visible=False)
    axes[0].set(yticks=y, yticklabels=mats, xlim=(.5, 1.07))
    axes[0].xaxis.set_major_formatter(lambda x, _: f"{100 * x:.0f}%")
    axes[1].set_xlim(0, by_mat.stock_value.max() * 1.22)
    axes[1].xaxis.set_major_formatter(lambda x, _: f"{x / 1e5:.0f}")
    axes[0].invert_yaxis()
    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=2, bbox_to_anchor=(.5, -.06))
    fig.suptitle("The flat rule over-stocks cheap, fast blanks and runs out of slow, imported ones", x=.01, ha="left", fontweight="bold")
    save(fig, "2_policy.png")

    # 3. Trade-off
    fig, ax = plt.subplots(figsize=(7.6, 4))
    ax.plot(curve.stock_value / 1e5, 100 * curve.value_fill, color=BLUE, marker="o", ms=4, label="Planned, same target for all blanks")
    ax.scatter([cur.stock_value / 1e5], [100 * cur.value_fill], color=ORANGE, s=70, zorder=3, label="Current rule")
    ax.scatter([by_class.stock_value / 1e5], [100 * by_class.value_fill], color=INK, marker="D", s=45, zorder=3, label="Planned by class")
    ax.annotate(f"{100 * cur.value_fill:.1f}% served\nRs {cur.stock_value / 1e5:.1f} lakh", (cur.stock_value / 1e5, 100 * cur.value_fill),
                xytext=(-12, -6), textcoords="offset points", ha="right", va="top", color=INK, fontsize=9)
    ax.annotate(f"{100 * by_class.value_fill:.1f}% served\nRs {by_class.stock_value / 1e5:.1f} lakh", (by_class.stock_value / 1e5, 100 * by_class.value_fill),
                xytext=(-10, 10), textcoords="offset points", ha="right", color=INK, fontsize=9)
    ax.set(xlabel="Average stock value (Rs lakh)", ylabel="Demand value served from stock (%)")
    ax.legend(loc="upper left")
    ax.set_title("The planned rule serves more demand value with less stock")
    save(fig, "3_tradeoff.png")

    # demo: one imported blank under both rules
    j = int(results[names[0]].assign(gap=lambda d: d.demand - d.served).query("material == 'High-index 1.67'").gap.idxmax())
    fig, ax = plt.subplots(figsize=(8, 3.8))
    fig.subplots_adjust(left=.09, right=.97, top=.86, bottom=.15)
    a, b = sims[names[0]][1][:, j], sims[names[2]][1][:, j]
    top = max(a.max(), b.max()) * 1.15

    def update(k):
        ax.clear()
        ax.plot(range(k), a[:k], color=ORANGE, label="Current rule")
        ax.plot(range(k), b[:k], color=BLUE, label="Planned")
        out = np.flatnonzero(a[:k] == 0)
        ax.scatter(out, np.zeros(len(out)), color=ORANGE, s=12, zorder=3)
        ax.set(xlim=(0, TEST), ylim=(-top * .04, top), xlabel="Day of the test quarter", ylabel="Blanks on the shelf")
        ax.legend(loc="upper right")
        ax.set_title(f"{skus.sku[j]} ({skus.material[j]}, {skus.coating[j]}): days at zero, current rule {int((a[:k] == 0).sum())}, planned {int((b[:k] == 0).sum())}", fontsize=10.5)

    save_gif(fig, update, list(range(4, TEST + 1, 3)) + [TEST] * 6, fps=8)

    plan_rop, plan_upto = policies[names[2]]
    out = skus[["sku", "material", "coating", "power", "abc", "unit_cost", "lead_mean", "mean", "sd"]].copy()
    out["reorder_point"], out["order_up_to"] = np.ceil(plan_rop), np.ceil(plan_upto)
    build_workbook(RESULTS / "lens_inventory_plan.xlsx", out, table, SERVICE, ORDER_COST, HOLDING, (COVER_REORDER, COVER_UPTO))
    out.round(2).to_csv(RESULTS / "reorder_plan.csv", index=False)
    table.round(4).to_csv(RESULTS / "policy_comparison.csv")
    by_mat.round(4).to_csv(RESULTS / "policy_by_material.csv", index=False)
    curve.round(4).to_csv(RESULTS / "service_tradeoff.csv", index=False)
    save_metrics({
        "skus": len(skus), "history_days": HISTORY, "test_days": TEST, "units_history": int(hist.sum()), "units_test": int(test.sum()),
        "a_skus": n_a, "a_share_pct": round(100 * n_a / len(skus)), "b_skus": int((skus.abc == "B").sum()), "c_skus": int((skus.abc == "C").sum()),
        "demand_value_test_lakh": round(results[names[0]].demand_value.sum() / 1e5, 1),
        "weekday_peak": round(float(factor.max()), 2), "weekday_low": round(float(factor.min()), 2),
        "current_fill_pct": round(100 * cur.fill_rate, 1), "current_value_fill_pct": round(100 * cur.value_fill, 1), "current_missed_lakh": round(cur.missed_value / 1e5, 2), "current_stock_lakh": round(cur.stock_value / 1e5, 2), "current_skus_short": int(cur.skus_short),
        "class_fill_pct": round(100 * by_class.fill_rate, 1), "class_value_fill_pct": round(100 * by_class.value_fill, 1), "class_missed_lakh": round(by_class.missed_value / 1e5, 2), "class_stock_lakh": round(by_class.stock_value / 1e5, 2), "class_skus_short": int(by_class.skus_short),
        "same97_fill_pct": round(100 * table.iloc[1].fill_rate, 1), "same97_stock_lakh": round(table.iloc[1].stock_value / 1e5, 2),
        "stock_change_pct": round(100 * (by_class.stock_value / cur.stock_value - 1), 1),
        "holding_saving_per_year": round((cur.stock_value - by_class.stock_value) * HOLDING),
        "cr39_current_stock_lakh": round(by_mat.query(f"policy == @names[0] and material == 'CR-39 1.50'").stock_value.iloc[0] / 1e5, 2),
        "cr39_class_stock_lakh": round(by_mat.query(f"policy == @names[2] and material == 'CR-39 1.50'").stock_value.iloc[0] / 1e5, 2),
        "hi174_current_fill_pct": round(100 * by_mat.query(f"policy == @names[0] and material == 'High-index 1.74'").fill_rate.iloc[0], 1),
        "hi174_class_fill_pct": round(100 * by_mat.query(f"policy == @names[2] and material == 'High-index 1.74'").fill_rate.iloc[0], 1),
        "hi167_current_fill_pct": round(100 * by_mat.query(f"policy == @names[0] and material == 'High-index 1.67'").fill_rate.iloc[0], 1),
        "hi167_class_fill_pct": round(100 * by_mat.query(f"policy == @names[2] and material == 'High-index 1.67'").fill_rate.iloc[0], 1),
        "curve_value_fill_at_current_stock_pct": round(100 * float(np.interp(cur.stock_value, curve.stock_value, curve.value_fill)), 1),
        "orders_current": int(cur.orders), "orders_class": int(by_class.orders),
    })


if __name__ == "__main__":
    main()

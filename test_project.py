"""Checks for the lens inventory planner. Run: python test_project.py"""
import json
import unittest

import numpy as np
from openpyxl import load_workbook

import run
from style import RESULTS


class Setup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skus = run.make_skus()
        demand = run.make_demand(cls.skus)
        cls.hist, cls.test = demand[:run.HISTORY], demand[run.HISTORY:]
        cls.q = run.query(cls.skus, cls.hist)
        sk = cls.skus.merge(cls.q["abc"][["sku", "abc"]])
        sk["mean"], sk["sd"] = cls.hist[-90:].mean(0), cls.hist[-90:].std(0)
        cls.sk = sk


class TestData(Setup):
    def test_one_row_per_blank(self):
        self.assertEqual(len(self.skus), 120)
        self.assertTrue(self.skus.sku.is_unique)

    def test_same_data_every_run(self):
        self.assertTrue(np.array_equal(run.make_demand(self.skus), run.make_demand(self.skus)))

    def test_abc_matches_pandas(self):
        """The SQL running total agrees with the same sum done in pandas, and classes follow the 80/95 cut-offs."""
        value = (self.hist.sum(0) * self.skus.unit_cost.values)
        order = np.argsort(-value, kind="stable")
        share = np.cumsum(value[order]) / value.sum()
        abc = self.q["abc"]
        self.assertTrue(np.allclose(abc.running_share.values, share, atol=1e-4))
        before = share - value[order] / value.sum()
        self.assertTrue(((before < .80) == (abc.abc == "A").values).all())
        self.assertEqual(abc.abc.iloc[-1], "C")


class TestPolicy(Setup):
    def test_units_add_up(self):
        rop, upto = run.plan(self.sk, z=1.88)
        served, stock, _ = run.simulate(self.sk, self.test, rop, upto)
        self.assertTrue((served <= self.test).all())
        self.assertTrue((stock >= 0).all())

    def test_safety_stock_formula(self):
        """Reorder point = demand over the lead time + z x spread of that demand (lead time spread 25%)."""
        rop, _ = run.plan(self.sk, z=2.0)
        x = self.sk.iloc[0]
        expect = x["mean"] * x.lead_mean + 2.0 * np.sqrt(x.lead_mean * x["sd"] ** 2 + x["mean"] ** 2 * (.25 * x.lead_mean) ** 2)
        self.assertAlmostEqual(rop[0], expect, places=6)

    def test_more_safety_more_service(self):
        """Raising the target from z=1 to z=2.5 should hold more stock and serve more."""
        out = []
        for z in (1.0, 2.5):
            rop, upto = run.plan(self.sk, z=z)
            s = run.summary(run.score(self.sk, self.test, *run.simulate(self.sk, self.test, rop, upto)))
            out.append(s)
        self.assertGreater(out[1].stock_value, out[0].stock_value)
        self.assertGreater(out[1].value_fill, out[0].value_fill)

    def test_flat_rule_fails_long_lead_blanks(self):
        """With a 30-day reorder point, blanks with 28-day lead times run short more often than 5-day ones."""
        rop, upto = run.plan(self.sk, cover=(30, 45))
        sc = run.score(self.sk, self.test, *run.simulate(self.sk, self.test, rop, upto))
        rate = sc.groupby("material").apply(lambda g: g.served.sum() / g.demand.sum())
        self.assertLess(rate["High-index 1.74"], rate["CR-39 1.50"])


class TestOutputs(unittest.TestCase):
    def test_headline_numbers(self):
        m = json.loads((RESULTS / "metrics.json").read_text())
        self.assertGreater(m["class_value_fill_pct"], m["current_value_fill_pct"])
        self.assertLess(m["class_stock_lakh"], m["current_stock_lakh"])
        self.assertLess(m["class_skus_short"], m["current_skus_short"])

    def test_workbook_has_formulas(self):
        ws = load_workbook(RESULTS / "lens_inventory_plan.xlsx")["Reorder plan"]
        self.assertTrue(str(ws["L12"].value).startswith("="))
        self.assertTrue(str(ws["C4"].value).endswith("NORM.S.INV(B4)"))


if __name__ == "__main__":
    unittest.main(verbosity=1)

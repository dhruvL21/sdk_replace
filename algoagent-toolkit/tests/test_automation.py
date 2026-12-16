from decimal import Decimal
import unittest

from algoagent_toolkit import Action, aggregate, find_plan, outlier_indices, read_csv, reconcile


class AutomationTests(unittest.TestCase):
    def test_lowest_cost_plan(self):
        actions = [
            Action("expensive", ("done",), cost=10),
            Action("prepare", ("prepared",), requires=("input",), removes=("input",), cost=2),
            Action("review", ("done",), requires=("prepared",), requires_approval=True),
            Action("no_change", ("input",), requires=("input",), cost=0),
        ]
        plan = find_plan(actions, initial=["input"], goals=["done"])
        self.assertEqual([action.name for action in plan.actions], ["prepare", "review"])
        self.assertTrue(plan.actions[-1].requires_approval)
        self.assertEqual(plan.cost, 3)
        self.assertNotIn("input", plan.facts)

    def test_goal_planning_boundaries(self):
        self.assertIsNone(find_plan([], initial=[], goals=["missing"]))
        self.assertEqual(find_plan([], initial=["done"], goals=["done"]).actions, ())
        with self.assertRaises(ValueError):
            find_plan([Action("bad", ("done",), cost=-1)], initial=[], goals=["done"])
        with self.assertRaises(RuntimeError):
            find_plan([Action("step", ("done",))], initial=[], goals=["done"], max_states=1)

    def test_csv_grouping_and_reconciliation(self):
        orders = read_csv("id,currency,total\nA,USD,0.30\nB,EUR,10\nC,USD,10\n")
        paid = read_csv("id,currency,total\nA,USD,0.1\nA,USD,0.2\nB,EUR,9\nD,USD,1\n")
        groups = aggregate(paid, by=["id", "currency"], value="total")
        self.assertEqual(groups[0].mean, Decimal("0.15"))
        report = reconcile(orders, paid, by=("id", "currency"), value="total")
        self.assertEqual([r.status for r in report], ["matched", "mismatch", "missing", "unexpected"])
        self.assertEqual(report[1].delta, -1)
        self.assertEqual(outlier_indices([1, 2, 2, 2, 3, 100]), [5])

    def test_invalid_records(self):
        for text in ("", "x,x\n1,2", "x,y\n1", "x,y\n1,2,3"):
            with self.assertRaises(ValueError):
                read_csv(text)
        with self.assertRaises(ValueError):
            aggregate([{"x": "NaN"}], by=[], value="x")
        with self.assertRaises(ValueError):
            reconcile([{"id": "", "x": 1}], [], by=["id"], value="x")

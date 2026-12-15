import unittest
from datetime import date,timedelta
from decimal import Decimal
from algoagent import InventoryAgent, MemoryStore, Product
from algoagent import algorithms as a

def product(sku,name,size,stock,sold,age):
    return Product(sku,name,size,stock,Decimal("100"),date.today()-timedelta(days=200),date.today()-timedelta(days=age),sold,5,5)

class SDKTests(unittest.TestCase):
    def setUp(self):
        self.store=MemoryStore([
            product("DJ-S","Denim Jacket","S",120,60,1),
            product("DJ-M","Denim Jacket","M",80,30,2),
            product("DJ-L","Denim Jacket","L",35,0,115),
            product("T-S","Basic Tee","S",5,90,1),
        ])
        self.agent=InventoryAgent(self.store,writes_enabled=True)

    def test_dead_and_context(self):
        r=self.agent.run("Show dead stock and total value")
        self.assertEqual([x["sku"] for x in r.rows],["DJ-L"])
        self.assertIn("3,500.00",r.message)
        self.assertIn("3,500.00",self.agent.run("What is their total value?").message)

    def test_analytics(self):
        self.assertEqual(self.agent.run("Show stockouts within 7 days").rows[0]["sku"],"T-S")
        self.assertEqual(self.agent.run("Forecast demand for 30 days").rows[0]["forecast units"],60)
        self.assertEqual(self.agent.run("Which products should I reorder?").rows[0]["sku"],"T-S")
        self.assertEqual(len(self.agent.run("Show ABC analysis").rows),4)
        self.assertEqual(self.agent.run("Show slow-moving products").rows[0]["sku"],"DJ-L")
        self.assertEqual(self.agent.run("Show stock coverage").rows[0]["days cover"],60)
        self.assertEqual(self.agent.run("Show sales velocity").rows[0]["units/day"],2)

    def test_ambiguous_multi_size(self):
        self.assertIn("per size",self.agent.run("Add 50 units in denim jackets of size S and M").message)
        self.assertEqual(self.store.products()[0].stock,120)
        self.assertIn("Preview",self.agent.run("50 each").message)
        self.assertEqual(self.store.products()[0].stock,120)
        self.assertEqual(self.agent.run("confirm").rows[0]["after"],170)
        self.assertEqual(self.store.products()[1].stock,130)
        self.assertIn("No pending",self.agent.run("confirm").message)
        self.assertEqual(self.store.products()[2].stock,35)

    def test_remove_cancel(self):
        self.assertIn("Preview",self.agent.run("Remove 5 units from Denim Jacket size S").message)
        self.agent.run("cancel")
        self.assertIn("No pending",self.agent.run("confirm").message)
        self.assertEqual(self.store.products()[0].stock,120)

    def test_remove_commit(self):
        self.agent.run("Remove 5 units from Denim Jacket size S")
        self.agent.run("confirm")
        self.assertEqual(self.store.products()[0].stock,115)

    def test_invalid_writes(self):
        for q in ["add 5 to Denim Jacket","add 0 to DJ-S","remove 999 from DJ-S","add 5 to nonexistent","add 5 to Denim Jacket size XXL","add 5 to DJ-S and remove 2 from DJ-M","do not add 5 to DJ-S"]:
            with self.subTest(q=q):
                self.agent.run(q)
                self.assertIn("No pending",self.agent.run("confirm").message)
        self.assertEqual(self.store.products()[0].stock,120)

    def test_stale_plan_is_atomic(self):
        self.agent.run("Add 5 units to Denim Jacket size S and M each")
        self.store.adjust([("DJ-M",1,80)],"other")
        self.assertIn("Stock changed",self.agent.run("confirm").message)
        self.assertEqual(self.store.products()[0].stock,120)
        self.assertEqual(self.store.products()[1].stock,81)

    def test_idempotency(self):
        changes=[("DJ-S",5,120)]
        self.assertEqual(self.store.adjust(changes,"x"),self.store.adjust(changes,"x"))
        self.assertEqual(self.store.products()[0].stock,125)
        with self.assertRaises(ValueError): self.store.adjust([("DJ-S",6,125)],"x")

    def test_read_only(self):
        agent=InventoryAgent(self.store)
        self.assertIn("disabled",agent.run("add 5 to DJ-S").message)

    def test_product_filter(self):
        self.assertEqual(len(self.agent.run("Show denim jackets").rows),3)

    def test_scoped_chat_reads(self):
        self.assertEqual([r["sku"] for r in self.agent.run("Show Denim Jacket size S").rows], ["DJ-S"])
        self.assertEqual([r["sku"] for r in self.agent.run("Show Denim Jacket DJ-S").rows], ["DJ-S"])
        self.assertEqual(
            [r["sku"] for r in self.agent.run("Show stock coverage for DJ-S and DJ-M").rows],
            ["DJ-S", "DJ-M"],
        )
        result = self.agent.run("Forecast demand for Denim Jacket size M for 30 days")
        self.assertEqual([(r["sku"], r["forecast units"]) for r in result.rows], [("DJ-M", 30)])
        for prompt in ("Show unknown product", "Show stock coverage for missing-sku", "Show Denim Jacket size XXL"):
            with self.subTest(prompt=prompt):
                self.assertEqual(self.agent.run(prompt).rows, [])
        self.assertEqual(len(self.agent.run("Show inventory").rows), 4)

    def test_invalid_day_counts(self):
        for days in ("-7", "1.5", "0", "366", "9" * 4500):
            with self.subTest(days=days[:10]):
                response = self.agent.run(f"Forecast demand for {days} days")
                self.assertIn("Unsupported", response.message)
                self.assertEqual(response.rows, [])

    def test_analytics_round_whole_units_exactly(self):
        item = product("P", "Product", "S", 115, 23, 1)
        self.assertEqual(a.forecast(item, 150), 115)
        self.assertTrue(a.stockout(item, 150))

    def test_structured_query_does_not_change_chat_state(self):
        self.agent.run("Show dead stock")
        self.agent.run("Add 5 to DJ-S")
        result = self.agent.query("forecast", skus=["DJ-M"], days=15)
        self.assertEqual(result.rows[0]["sku"], "DJ-M")
        self.assertEqual(result.rows[0]["forecast units"], 15)
        self.assertEqual(self.agent.query("list", skus=[]).rows, [])
        self.assertIn("Inventory updated successfully", self.agent.run("confirm").message)
        self.assertEqual([r["sku"] for r in self.agent.run("What is their total value?").rows], ["DJ-L"])
        for operation, args in [
            ("remove", {}), ("forecast", {"days": True}), ("forecast", {"days": 0}),
            ("list", {"skus": ["DJ-S", "missing"]}), ("list", {"skus": "DJ-S"}),
        ]:
            with self.subTest(operation=operation, args=args), self.assertRaises(ValueError):
                self.agent.query(operation, **args)

    def test_stock_write_uses_exact_sku_and_numeric_size(self):
        store = MemoryStore([product("WS-42", "White Sneakers", "42", 20, 0, 1)])
        agent = InventoryAgent(store, writes_enabled=True)
        self.assertIn("not found", agent.run("Add 5 to WS/42").message)
        self.assertIn("Preview", agent.run("Add 5 to White Sneakers size 42.").message)
        self.assertEqual(agent.run("confirm").rows[0]["after"], 25)

    def test_mutating_adjustment_result_does_not_corrupt_retry(self):
        changes = [("DJ-S", 5, 120)]
        response = self.store.adjust(changes, "retry")
        response[0]["after"] = -1
        self.assertEqual(self.store.adjust(changes, "retry")[0]["after"], 125)

if __name__=="__main__":
    unittest.main()

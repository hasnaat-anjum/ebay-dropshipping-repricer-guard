import json, os, tempfile, unittest
from repricer.imports import import_listings_csv, import_competitors_csv
from repricer.demo import demo_store
from repricer import reports
from repricer.cli import main
from repricer.store import Store

LISTINGS = """SKU,Title,Current Price,Supplier Cost,Strategy,Units Sold 30d
LED-1,LED Strip,24.99,11.50,undercut,64
BAD-1,Missing cost,9.99,,undercut,3
"""
COMPS = """SKU,Seller,Competitor Price,Shipping,Date
LED-1,bright-deals,22.99,0,2026-12-30T00:00:00+00:00
LED-1,home-glow,21.49,3.99,2026-12-30T00:00:00+00:00
,orphan,5.00,0,
"""

class TestImports(unittest.TestCase):
    def test_listings_aliases(self):
        rows, errors = import_listings_csv(LISTINGS)
        self.assertEqual(len(rows), 1); self.assertEqual(len(errors), 1)
        self.assertEqual(rows[0]["price_cents"], 2499)
        self.assertEqual(rows[0]["units_sold_30d"], 64)
    def test_competitors_aliases(self):
        rows, errors = import_competitors_csv(COMPS)
        self.assertEqual(len(rows), 2); self.assertEqual(len(errors), 1)
        self.assertEqual(rows[1]["shipping_cents"], 399)

class TestReports(unittest.TestCase):
    def setUp(self): self.store = demo_store()
    def test_text_report(self):
        t = reports.render_text(self.store)
        self.assertIn("LED-STRIP-5M", t); self.assertIn("Alerts:", t)
    def test_markdown_report(self):
        self.assertIn("| SKU |", reports.render_markdown(self.store))
    def test_html_report_escapes(self):
        self.store["listings"]["LED-STRIP-5M"]["title"] = "<script>x</script>"
        h = reports.render_html(self.store)
        self.assertNotIn("<script>x", h); self.assertIn("&lt;script&gt;", h)
    def test_csv_report(self):
        self.assertIn("sku,title,action", reports.decisions_csv(self.store))
    def test_json_report(self):
        data = json.loads(reports.render_json(self.store))
        self.assertEqual(data["listings"], 8)
    def test_ebay_export_only_changes_with_item_id(self):
        text, n = reports.ebay_revise_csv(self.store)
        self.assertGreater(n, 0)
        self.assertIn("Revise", text)
        self.assertNotIn("TRAVEL", text)  # hold = no revise row (item id only, no sku)
    def test_dashboard_counts(self):
        db = reports.dashboard(self.store)
        self.assertEqual(db["listings"], 8)
        self.assertEqual(sum(db["actions"].values()), 8)

class TestCliAndStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db = os.path.join(self.tmp, "store.json")
    def run_cli(self, *argv):
        return main(["--db", self.db, *argv])
    def test_demo_evaluate_apply_history(self):
        self.assertEqual(self.run_cli("demo"), 0)
        self.assertEqual(self.run_cli("evaluate"), 0)
        self.assertEqual(self.run_cli("apply"), 0)
        st = Store(self.db)
        self.assertGreater(len(st.data["history"]), 0)
        self.assertTrue(os.path.exists(self.db + ".bak"))
        self.assertEqual(self.run_cli("history"), 0)
    def test_add_listing_and_competitor(self):
        self.assertEqual(self.run_cli("add-listing", "--sku", "X1", "--price", "19.99",
                                      "--supplier-cost", "8.00"), 0)
        self.assertEqual(self.run_cli("add-competitor", "--sku", "X1", "--seller", "rival",
                                      "--price", "17.99"), 0)
        self.assertEqual(self.run_cli("evaluate", "--format", "json"), 0)
    def test_add_competitor_unknown_sku(self):
        self.assertEqual(self.run_cli("add-competitor", "--sku", "NOPE", "--seller", "r",
                                      "--price", "1.00"), 1)
    def test_import_and_export(self):
        lf = os.path.join(self.tmp, "l.csv"); cf = os.path.join(self.tmp, "c.csv")
        open(lf, "w").write(LISTINGS); open(cf, "w").write(COMPS)
        self.assertEqual(self.run_cli("import", "listings", lf), 0)
        self.assertEqual(self.run_cli("import", "competitors", cf), 0)
        out = os.path.join(self.tmp, "revise.csv")
        self.assertEqual(self.run_cli("export-ebay", "--out", out), 0)
        self.assertTrue(os.path.exists(out))
    def test_settings(self):
        self.assertEqual(self.run_cli("settings", "--min-profit", "4.00",
                                      "--own-seller", "my-store"), 0)
        self.assertEqual(Store(self.db).data["settings"]["min_profit_cents"], 400)
    def test_simulate_empty(self):
        self.assertEqual(self.run_cli("simulate"), 0)

if __name__ == "__main__":
    unittest.main()

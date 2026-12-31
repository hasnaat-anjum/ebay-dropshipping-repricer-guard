import unittest
from datetime import datetime, timezone, timedelta
from repricer.store import empty_store, now_iso
from repricer.engine import evaluate, evaluate_all, alerts, simulate, eligible_competitors
from repricer.demo import demo_store

def listing(**kw):
    d = {"sku": "A", "title": "Widget", "item_id": "123", "condition": "new",
         "price_cents": 2499, "shipping_charged_cents": 0, "supplier_cost_cents": 1150,
         "supplier_shipping_cents": 0, "other_cost_cents": 0, "strategy": "undercut",
         "undercut_cents": 10, "within_pct": 3.0, "premium_cents": 150,
         "units_sold_30d": 10, "last_applied_at": None}
    d.update(kw); return d

def comp(price, seller="rival", **kw):
    d = {"sku": "A", "seller": seller, "price_cents": price, "shipping_cents": 0,
         "condition": "new", "in_stock": True, "observed_at": now_iso(), "url": ""}
    d.update(kw); return d

class TestEngine(unittest.TestCase):
    def setUp(self):
        self.s = empty_store()["settings"]

    def test_undercut_cheapest(self):
        d = evaluate(listing(), [comp(2299), comp(2399, "b")], self.s)
        self.assertEqual(d["action"], "lower"); self.assertEqual(d["new_price_cents"], 2289)
    def test_shipping_counts_in_total(self):
        # rival $21.49 + $3.99 shipping = $25.48 total, dearer than our $24.99
        d = evaluate(listing(), [comp(2149, shipping_cents=399)], self.s)
        self.assertEqual(d["action"], "raise")  # undercut target 2538 > current
        self.assertEqual(d["new_price_cents"], 2538)
    def test_match_strategy(self):
        d = evaluate(listing(strategy="match"), [comp(2299)], self.s)
        self.assertEqual(d["new_price_cents"], 2299)
    def test_within_percent_holds(self):
        d = evaluate(listing(strategy="within_percent", price_cents=3250, supplier_cost_cents=1600),
                     [comp(3199)], self.s)
        self.assertEqual(d["action"], "hold")  # 3250 is within 3% of 3199 (cap 3294)
    def test_premium_strategy(self):
        d = evaluate(listing(strategy="premium", price_cents=8999, supplier_cost_cents=5200),
                     [comp(9299)], self.s)
        self.assertEqual(d["new_price_cents"], 9449)
    def test_hold_strategy(self):
        d = evaluate(listing(strategy="hold"), [comp(1999)], self.s)
        self.assertEqual(d["action"], "hold")
    def test_never_below_floor(self):
        d = evaluate(listing(), [comp(1299)], self.s)
        self.assertEqual(d["action"], "at_floor_cannot_compete")
        self.assertEqual(d["new_price_cents"], 2499)  # hold, do not chase to floor
        self.assertGreater(d["floor_price_cents"], 1299)
    def test_below_floor_raises_first(self):
        d = evaluate(listing(price_cents=1500, supplier_cost_cents=1900), [comp(2599)], self.s)
        self.assertEqual(d["action"], "raise_to_floor")
        self.assertEqual(d["severity"], "critical")
    def test_no_competitors(self):
        d = evaluate(listing(), [], self.s)
        self.assertEqual(d["action"], "no_competitors")
    def test_own_listing_ignored(self):
        self.s["own_seller"] = "my-store"
        d = evaluate(listing(), [comp(999, seller="my-store")], self.s)
        self.assertEqual(d["action"], "no_competitors")
        self.assertEqual(len(d["excluded"]), 1)
    def test_out_of_stock_ignored(self):
        d = evaluate(listing(), [comp(999, in_stock=False)], self.s)
        self.assertEqual(d["action"], "no_competitors")
    def test_condition_mismatch_ignored(self):
        d = evaluate(listing(), [comp(999, condition="used")], self.s)
        self.assertEqual(d["action"], "no_competitors")
    def test_outlier_ignored(self):
        comps = [comp(2299), comp(2399, "b"), comp(2499, "c"), comp(499, "scam")]
        elig, excl = eligible_competitors(listing(), comps, self.s)
        self.assertEqual(len(elig), 3); self.assertEqual(len(excl), 1)
    def test_max_change_cap(self):
        # competitor far above: raise capped at +20% of 2499 = 2998 (2499+499)
        d = evaluate(listing(), [comp(4999)], self.s)
        self.assertEqual(d["new_price_cents"], 2499 + round(2499 * 0.20))
    def test_min_change_ignored(self):
        d = evaluate(listing(strategy="match"), [comp(2501)], self.s)
        self.assertEqual(d["action"], "hold")
    def test_cooldown_blocks(self):
        recent = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        d = evaluate(listing(last_applied_at=recent), [comp(2299)], self.s)
        self.assertEqual(d["action"], "blocked_cooldown")
    def test_cooldown_expired(self):
        old = (datetime.now(timezone.utc) - timedelta(hours=48)).isoformat()
        d = evaluate(listing(last_applied_at=old), [comp(2299)], self.s)
        self.assertEqual(d["action"], "lower")
    def test_rank_estimate(self):
        d = evaluate(listing(), [comp(2299), comp(2399, "b"), comp(2699, "c")], self.s)
        self.assertEqual(d["rank_before"], 3); self.assertEqual(d["rank_after"], 1)
    def test_raise_when_competitors_up(self):
        d = evaluate(listing(), [comp(2799)], self.s)
        self.assertEqual(d["action"], "raise")
    def test_demo_covers_actions(self):
        store = demo_store()
        actions = {d["sku"]: d["action"] for d in evaluate_all(store)}
        self.assertEqual(actions["DESK-LAMP"], "raise_to_floor")
        self.assertEqual(actions["WATER-BOTTLE-1L"], "at_floor_cannot_compete")
        self.assertEqual(actions["LED-STRIP-5M"], "lower")
        self.assertEqual(actions["TRAVEL-ORGANIZER"], "hold")
    def test_alerts_include_critical(self):
        store = demo_store()
        al = alerts(store, evaluate_all(store))
        self.assertTrue(any(a[0] == "critical" for a in al))
    def test_simulate_replays(self):
        store = empty_store()
        store["listings"] = {"A": listing()}
        store["competitors"] = [comp(2299, observed_at="2026-12-01T00:00:00+00:00"),
                                comp(2199, observed_at="2026-12-08T00:00:00+00:00")]
        rows = simulate(store)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["to_cents"], 2289)
        self.assertEqual(rows[1]["to_cents"], 2189)

if __name__ == "__main__":
    unittest.main()

import unittest
from repricer.money import parse_money, fmt, ebay_fee, profit_cents, margin_pct, floor_price

class TestMoney(unittest.TestCase):
    def test_parse_plain(self): self.assertEqual(parse_money("24.99"), 2499)
    def test_parse_dollar(self): self.assertEqual(parse_money("$1,299.00"), 129900)
    def test_parse_empty(self): self.assertEqual(parse_money(""), 0)
    def test_parse_bad(self):
        with self.assertRaises(ValueError): parse_money("abc")
    def test_fmt(self): self.assertEqual(fmt(2499), "$24.99")
    def test_fmt_negative(self): self.assertEqual(fmt(-150), "-$1.50")
    def test_fmt_thousands(self): self.assertEqual(fmt(129900), "$1,299.00")
    def test_fee_default(self):  # 13.25% of $24.99 = $3.31 + $0.30
        self.assertEqual(ebay_fee(2499), 361)
    def test_fee_zero(self): self.assertEqual(ebay_fee(0), 0)
    def test_profit(self):  # 2499 - 361 fee - 1150 cost
        self.assertEqual(profit_cents(2499, 0, 1150), 988)
    def test_profit_with_shipping(self):
        # total 2999, fee 397+30=427? 2999*1325/10000=397.37->397, +30=427; 2999-427-1150-200
        self.assertEqual(profit_cents(2499, 500, 1150, 200), 1222)
    def test_margin(self): self.assertEqual(margin_pct(500, 2000), 25.0)
    def test_margin_zero_total(self): self.assertEqual(margin_pct(500, 0), 0.0)
    def test_floor_meets_min_profit(self):
        f = floor_price(0, 1150, min_profit=300, min_margin_pct=15.0)
        self.assertGreaterEqual(profit_cents(f, 0, 1150), 300)
        self.assertGreaterEqual(margin_pct(profit_cents(f, 0, 1150), f), 15.0)
    def test_floor_is_minimal(self):
        f = floor_price(0, 1150, min_profit=300, min_margin_pct=15.0)
        p = profit_cents(f - 1, 0, 1150)
        self.assertTrue(p < 300 or margin_pct(p, f - 1) < 15.0)
    def test_floor_margin_dominates(self):
        f = floor_price(0, 100, min_profit=100, min_margin_pct=50.0)
        self.assertGreaterEqual(margin_pct(profit_cents(f, 0, 100), f), 50.0)
    def test_floor_higher_cost_higher_floor(self):
        self.assertLess(floor_price(0, 500, min_profit=300), floor_price(0, 1500, min_profit=300))

if __name__ == "__main__":
    unittest.main()

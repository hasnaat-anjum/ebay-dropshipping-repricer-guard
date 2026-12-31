"""Exact money maths. Everything is integer cents; no float drift."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

def parse_money(value):
    """'12.99', '$12.99', '1,299.00', 12.99, 1299(int=cents? no, dollars) -> cents int.
    Ints are treated as whole dollars only when passed via CLI strings; internal
    code always passes cents explicitly. Strings are the public input."""
    if value is None or value == "":
        return 0
    if isinstance(value, int):
        return value * 100
    s = str(value).strip().replace("$", "").replace(",", "").replace("£", "")
    try:
        d = Decimal(s)
    except InvalidOperation:
        raise ValueError(f"not a money amount: {value!r}")
    return int((d * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

def fmt(cents):
    sign = "-" if cents < 0 else ""
    cents = abs(int(cents))
    return f"{sign}${cents // 100:,}.{cents % 100:02d}"

def ebay_fee(total_cents, fee_bps=1325, fixed_cents=30):
    """Final value fee on (item price + shipping charged). Default 13.25% + $0.30,
    the common most-categories rate; configurable per listing/store."""
    if total_cents <= 0:
        return 0
    return (total_cents * fee_bps + 5000) // 10000 + fixed_cents

def profit_cents(price, shipping_charged, supplier_cost, supplier_shipping=0,
                 other_cost=0, fee_bps=1325, fixed_cents=30):
    total = price + shipping_charged
    return total - ebay_fee(total, fee_bps, fixed_cents) - supplier_cost - supplier_shipping - other_cost

def margin_pct(profit, total):
    return round(100.0 * profit / total, 2) if total > 0 else 0.0

def floor_price(shipping_charged, supplier_cost, supplier_shipping=0, other_cost=0,
                min_profit=0, min_margin_pct=0.0, fee_bps=1325, fixed_cents=30):
    """Lowest item price (cents) that still clears BOTH the minimum profit in
    dollars and the minimum margin %. Solved by binary search on the exact
    profit function, so fee rounding can never push it a cent under."""
    def ok(price):
        p = profit_cents(price, shipping_charged, supplier_cost, supplier_shipping,
                         other_cost, fee_bps, fixed_cents)
        return p >= min_profit and margin_pct(p, price + shipping_charged) >= min_margin_pct
    lo, hi = 1, 10_000_000  # $0.01 .. $100,000
    if ok(lo):
        return lo
    while lo < hi:
        mid = (lo + hi) // 2
        if ok(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo

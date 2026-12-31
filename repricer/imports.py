"""CSV import with header aliases, so exports from spreadsheets just work."""
import csv, io
from .money import parse_money
from .store import now_iso

LISTING_ALIASES = {
    "sku": ["sku", "item id", "itemid", "item number", "custom label", "id"],
    "title": ["title", "name", "product", "listing title"],
    "price": ["price", "current price", "start price", "startprice", "listing price"],
    "shipping_charged": ["shipping charged", "shipping", "postage charged"],
    "supplier_cost": ["supplier cost", "cost", "supplier price", "buy price"],
    "supplier_shipping": ["supplier shipping", "supplier postage"],
    "other_cost": ["other cost", "packaging", "extra cost"],
    "strategy": ["strategy", "repricing strategy"],
    "condition": ["condition"],
    "item_id": ["ebay item id", "ebay id"],
    "units_sold_30d": ["units sold 30d", "sold 30d", "monthly sales", "units sold"],
}
COMP_ALIASES = {
    "sku": LISTING_ALIASES["sku"],
    "seller": ["seller", "competitor", "competitor seller", "store"],
    "price": ["price", "competitor price", "item price"],
    "shipping": ["shipping", "postage", "shipping cost"],
    "condition": ["condition"],
    "in_stock": ["in stock", "stock", "available"],
    "observed_at": ["observed at", "date", "checked", "observed"],
    "url": ["url", "link", "listing url"],
}

def _map(row, aliases):
    low = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
    out = {}
    for field, names in aliases.items():
        for n in names:
            if n in low and low[n] != "":
                out[field] = low[n]
                break
    return out

def import_listings_csv(text):
    listings, errors = [], []
    for i, row in enumerate(csv.DictReader(io.StringIO(text)), start=2):
        m = _map(row, LISTING_ALIASES)
        if not m.get("sku") or not m.get("price") or not m.get("supplier_cost"):
            errors.append(f"row {i}: needs sku, price and supplier cost — skipped")
            continue
        try:
            listings.append({
                "sku": m["sku"], "title": m.get("title", m["sku"]),
                "item_id": m.get("item_id", ""), "condition": m.get("condition", "new").lower(),
                "price_cents": parse_money(m["price"]),
                "shipping_charged_cents": parse_money(m.get("shipping_charged", "0")),
                "supplier_cost_cents": parse_money(m["supplier_cost"]),
                "supplier_shipping_cents": parse_money(m.get("supplier_shipping", "0")),
                "other_cost_cents": parse_money(m.get("other_cost", "0")),
                "strategy": (m.get("strategy") or "undercut").lower().replace(" ", "_"),
                "undercut_cents": 10, "within_pct": 3.0, "premium_cents": 100,
                "units_sold_30d": int(float(m.get("units_sold_30d") or 0)),
                "last_applied_at": None,
            })
        except (ValueError, TypeError) as e:
            errors.append(f"row {i}: {e} — skipped")
    return listings, errors

def import_competitors_csv(text):
    comps, errors = [], []
    for i, row in enumerate(csv.DictReader(io.StringIO(text)), start=2):
        m = _map(row, COMP_ALIASES)
        if not m.get("sku") or not m.get("price"):
            errors.append(f"row {i}: needs sku and competitor price — skipped")
            continue
        try:
            comps.append({
                "sku": m["sku"], "seller": m.get("seller", ""),
                "price_cents": parse_money(m["price"]),
                "shipping_cents": parse_money(m.get("shipping", "0")),
                "condition": (m.get("condition") or "new").lower(),
                "in_stock": (m.get("in_stock") or "yes").lower() not in ("no", "0", "false", "out"),
                "observed_at": m.get("observed_at") or now_iso(),
                "url": m.get("url", ""),
            })
        except (ValueError, TypeError) as e:
            errors.append(f"row {i}: {e} — skipped")
    return comps, errors

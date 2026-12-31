"""Demo store: 8 listings covering every decision the engine can make."""
from .store import empty_store, now_iso

def _l(sku, title, price, cost, strategy="undercut", units=20, ship=0, **kw):
    d = {"sku": sku, "title": title, "item_id": "356" + sku[-7:], "condition": "new",
         "price_cents": price, "shipping_charged_cents": ship,
         "supplier_cost_cents": cost, "supplier_shipping_cents": 0, "other_cost_cents": 0,
         "strategy": strategy, "undercut_cents": 10, "within_pct": 3.0, "premium_cents": 150,
         "units_sold_30d": units, "last_applied_at": None}
    d.update(kw)
    return d

def _c(sku, seller, price, ship=0, **kw):
    d = {"sku": sku, "seller": seller, "price_cents": price, "shipping_cents": ship,
         "condition": "new", "in_stock": True, "observed_at": now_iso(), "url": ""}
    d.update(kw)
    return d

def demo_store():
    s = empty_store()
    s["settings"]["own_seller"] = "my-store"
    listings = [
        _l("LED-STRIP-5M", "LED Strip Lights 5m RGB Remote", 2499, 1150, units=64),
        _l("PHONE-STAND", "Aluminium Phone Stand Foldable", 1899, 720, strategy="match", units=41),
        _l("YOGA-MAT-6MM", "Non-Slip Yoga Mat 6mm Thick", 3299, 1600, strategy="within_percent", units=18),
        _l("MINI-PROJECTOR", "Mini Projector 1080p Home Cinema", 8999, 5200, strategy="premium", units=7),
        _l("WATER-BOTTLE-1L", "Insulated Water Bottle 1L Steel", 2199, 980, units=52),
        _l("DESK-LAMP", "LED Desk Lamp USB Rechargeable", 2799, 2100, units=12),  # below floor
        _l("PET-HAIR-ROLLER", "Pet Hair Remover Roller Reusable", 1499, 540, units=88),
        _l("TRAVEL-ORGANIZER", "Travel Cable Organizer Bag", 1699, 610, strategy="hold", units=9),
    ]
    s["listings"] = {l["sku"]: l for l in listings}
    s["competitors"] = [
        _c("LED-STRIP-5M", "bright-deals", 2299), _c("LED-STRIP-5M", "home-glow", 2149, 399),
        _c("LED-STRIP-5M", "my-store", 2499),                      # own listing, ignored
        _c("LED-STRIP-5M", "too-cheap-to-be-true", 499),           # outlier, ignored
        _c("PHONE-STAND", "desk-gear", 1749), _c("PHONE-STAND", "office-plus", 1899),
        _c("YOGA-MAT-6MM", "fit-store", 2999), _c("YOGA-MAT-6MM", "yoga-world", 3199),
        _c("MINI-PROJECTOR", "cinema-home", 9499), _c("MINI-PROJECTOR", "tech-bargains", 9299),
        _c("WATER-BOTTLE-1L", "hydro-shop", 1299),                 # below our floor
        _c("WATER-BOTTLE-1L", "bottle-king", 1399),
        _c("DESK-LAMP", "lamp-land", 2599),
        _c("PET-HAIR-ROLLER", "pet-paradise", 1449), _c("PET-HAIR-ROLLER", "fur-free", 1549),
        _c("PET-HAIR-ROLLER", "used-deals", 899, condition="used"),  # wrong condition, ignored
        _c("TRAVEL-ORGANIZER", "travel-pro", 1599),
    ]
    return s

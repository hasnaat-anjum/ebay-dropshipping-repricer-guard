"""Command line interface. Run `python -m repricer --help`."""
import argparse, os, sys
from .store import Store, now_iso
from .money import parse_money, fmt
from .engine import evaluate_all, simulate, STRATEGIES
from .imports import import_listings_csv, import_competitors_csv
from . import reports
from .demo import demo_store

def _load(args):
    return Store(args.db)

def cmd_demo(args):
    st = _load(args)
    st.data = demo_store()
    st.save()
    print(f"Demo store written to {args.db} (8 listings). Now run: evaluate")
    return 0

def cmd_add_listing(args):
    st = _load(args)
    st.data["listings"][args.sku] = {
        "sku": args.sku, "title": args.title or args.sku, "item_id": args.item_id or "",
        "condition": args.condition, "price_cents": parse_money(args.price),
        "shipping_charged_cents": parse_money(args.shipping_charged),
        "supplier_cost_cents": parse_money(args.supplier_cost),
        "supplier_shipping_cents": parse_money(args.supplier_shipping),
        "other_cost_cents": parse_money(args.other_cost),
        "strategy": args.strategy, "undercut_cents": parse_money(args.undercut),
        "within_pct": args.within_pct, "premium_cents": parse_money(args.premium),
        "units_sold_30d": args.units_sold_30d, "last_applied_at": None}
    st.save()
    print(f"Saved listing {args.sku} at {fmt(parse_money(args.price))} (strategy: {args.strategy})")
    return 0

def cmd_add_competitor(args):
    st = _load(args)
    if args.sku not in st.data["listings"]:
        print(f"Unknown SKU {args.sku} — add the listing first.", file=sys.stderr)
        return 1
    st.data["competitors"].append({
        "sku": args.sku, "seller": args.seller, "price_cents": parse_money(args.price),
        "shipping_cents": parse_money(args.shipping), "condition": args.condition,
        "in_stock": not args.out_of_stock, "observed_at": now_iso(), "url": args.url or ""})
    st.save()
    print(f"Recorded competitor {args.seller} at {fmt(parse_money(args.price))} for {args.sku}")
    return 0

def cmd_import(args):
    st = _load(args)
    with open(args.file, encoding="utf-8-sig") as f:
        text = f.read()
    if args.kind == "listings":
        rows, errors = import_listings_csv(text)
        for r in rows:
            old = st.data["listings"].get(r["sku"], {})
            r["last_applied_at"] = old.get("last_applied_at")
            st.data["listings"][r["sku"]] = r
    else:
        rows, errors = import_competitors_csv(text)
        st.data["competitors"].extend(rows)
    st.save()
    for e in errors:
        print("  " + e, file=sys.stderr)
    print(f"Imported {len(rows)} {args.kind} ({len(errors)} rows skipped)")
    return 0

def cmd_evaluate(args):
    st = _load(args)
    if args.format == "md":
        print(reports.render_markdown(st.data))
    elif args.format == "html":
        print(reports.render_html(st.data))
    elif args.format == "csv":
        print(reports.decisions_csv(st.data), end="")
    elif args.format == "json":
        print(reports.render_json(st.data))
    else:
        print(reports.render_text(st.data))
    return 0

def cmd_apply(args):
    """Apply recommended prices to the local store (your record of live prices)
    and stamp the cooldown. Export the eBay file to make them real on eBay."""
    st = _load(args)
    changed = 0
    for d in evaluate_all(st.data):
        if d["action"] in ("lower", "raise", "raise_to_floor") and \
                d["new_price_cents"] != d["current_price_cents"]:
            listing = st.data["listings"][d["sku"]]
            listing["price_cents"] = d["new_price_cents"]
            listing["last_applied_at"] = now_iso()
            st.data["history"].append({"at": now_iso(), "sku": d["sku"], "action": d["action"],
                                       "from_cents": d["current_price_cents"],
                                       "to_cents": d["new_price_cents"],
                                       "reasons": d["reasons"]})
            print(f"{d['sku']}: {fmt(d['current_price_cents'])} -> {fmt(d['new_price_cents'])}")
            changed += 1
    st.save()
    print(f"Applied {changed} price change(s) locally. "
          f"Run `export-ebay` to get the upload file for Seller Hub.")
    return 0

def cmd_export_ebay(args):
    st = _load(args)
    text, n = reports.ebay_revise_csv(st.data)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        print(f"Wrote {n} price revise(s) to {args.out} — check it, then upload in "
              f"Seller Hub > Reports > Uploads.")
    else:
        print(text, end="")
        print(f"# {n} revise(s)", file=sys.stderr)
    return 0

def cmd_simulate(args):
    st = _load(args)
    rows = simulate(st.data)
    if not rows:
        print("No dated competitor snapshots to replay yet. Import competitor CSVs "
              "with a date column on different days, then simulate.")
        return 0
    for r in rows:
        print(f"{r['date']}  {r['sku']:<18} {r['action']:<26} "
              f"{fmt(r['from_cents'])} -> {fmt(r['to_cents'])}  profit {fmt(r['profit_cents'])}")
    print(f"{len(rows)} simulated change(s) across the snapshot history.")
    return 0

def cmd_settings(args):
    st = _load(args)
    s = st.data["settings"]
    if args.own_seller is not None:
        s["own_seller"] = args.own_seller
    if args.min_profit is not None:
        s["min_profit_cents"] = parse_money(args.min_profit)
    if args.min_margin_pct is not None:
        s["min_margin_pct"] = args.min_margin_pct
    if args.max_change_pct is not None:
        s["max_change_pct"] = args.max_change_pct
    if args.cooldown_hours is not None:
        s["cooldown_hours"] = args.cooldown_hours
    st.save()
    print("Settings:", s)
    return 0

def cmd_history(args):
    st = _load(args)
    for h in st.data["history"][-args.limit:]:
        print(f"{h['at']}  {h['sku']:<18} {h['action']:<16} "
              f"{fmt(h['from_cents'])} -> {fmt(h['to_cents'])}")
    if not st.data["history"]:
        print("No applied changes yet.")
    return 0

def build_parser():
    p = argparse.ArgumentParser(prog="repricer",
        description="eBay Dropshipping Repricer Guard — reprice against competitors "
                    "without ever breaking your minimum profit.")
    p.add_argument("--db", default=os.environ.get("REPRICER_DB", "repricer.json"),
                   help="store file (default repricer.json)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="load the 8-listing demo store").set_defaults(fn=cmd_demo)
    a = sub.add_parser("add-listing", help="add/update one of your listings")
    a.add_argument("--sku", required=True); a.add_argument("--title")
    a.add_argument("--price", required=True, help="current eBay price, e.g. 24.99")
    a.add_argument("--supplier-cost", required=True)
    a.add_argument("--shipping-charged", default="0"); a.add_argument("--supplier-shipping", default="0")
    a.add_argument("--other-cost", default="0"); a.add_argument("--item-id")
    a.add_argument("--condition", default="new")
    a.add_argument("--strategy", choices=STRATEGIES, default="undercut")
    a.add_argument("--undercut", default="0.10"); a.add_argument("--within-pct", type=float, default=3.0)
    a.add_argument("--premium", default="1.00"); a.add_argument("--units-sold-30d", type=int, default=0)
    a.set_defaults(fn=cmd_add_listing)
    c = sub.add_parser("add-competitor", help="record one competitor price")
    c.add_argument("--sku", required=True); c.add_argument("--seller", required=True)
    c.add_argument("--price", required=True); c.add_argument("--shipping", default="0")
    c.add_argument("--condition", default="new"); c.add_argument("--out-of-stock", action="store_true")
    c.add_argument("--url")
    c.set_defaults(fn=cmd_add_competitor)
    i = sub.add_parser("import", help="import listings or competitors from CSV")
    i.add_argument("kind", choices=["listings", "competitors"]); i.add_argument("file")
    i.set_defaults(fn=cmd_import)
    e = sub.add_parser("evaluate", help="show repricing decisions (changes nothing)")
    e.add_argument("--format", choices=["text", "md", "html", "csv", "json"], default="text")
    e.set_defaults(fn=cmd_evaluate)
    sub.add_parser("apply", help="apply recommended prices to the local store").set_defaults(fn=cmd_apply)
    x = sub.add_parser("export-ebay", help="eBay bulk price-revise CSV")
    x.add_argument("--out")
    x.set_defaults(fn=cmd_export_ebay)
    sub.add_parser("simulate", help="replay dated competitor snapshots").set_defaults(fn=cmd_simulate)
    s = sub.add_parser("settings", help="view/update guardrail settings")
    s.add_argument("--own-seller"); s.add_argument("--min-profit")
    s.add_argument("--min-margin-pct", type=float); s.add_argument("--max-change-pct", type=float)
    s.add_argument("--cooldown-hours", type=float)
    s.set_defaults(fn=cmd_settings)
    h = sub.add_parser("history", help="applied price changes")
    h.add_argument("--limit", type=int, default=20)
    h.set_defaults(fn=cmd_history)
    return p

def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.fn(args)

if __name__ == "__main__":
    sys.exit(main())

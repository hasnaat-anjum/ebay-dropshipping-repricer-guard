"""Terminal / Markdown / HTML / CSV reports and the eBay bulk-revise export."""
import csv, html, io, json
from .money import fmt
from .engine import evaluate_all, alerts

def dashboard(store):
    decisions = evaluate_all(store)
    al = alerts(store, decisions)
    counts = {}
    for d in decisions:
        counts[d["action"]] = counts.get(d["action"], 0) + 1
    monthly_at_risk = 0
    for d in decisions:
        units = store["listings"][d["sku"]].get("units_sold_30d", 0)
        if d["action"] in ("lower", "raise", "raise_to_floor"):
            monthly_at_risk += (d["new_profit_cents"] - d["current_profit_cents"]) * units
    return {"listings": len(decisions), "actions": counts, "alerts": al,
            "decisions": decisions, "monthly_profit_delta_cents": monthly_at_risk}

def render_text(store):
    db = dashboard(store)
    lines = [f"Repricer Guard — {db['listings']} listings",
             "Actions: " + (", ".join(f"{k}={v}" for k, v in sorted(db['actions'].items())) or "none"),
             f"If applied, monthly per-unit profit effect at unchanged volume (rank gain not counted): {fmt(db['monthly_profit_delta_cents'])} "
             f"(based on your units-sold-30d figures)", ""]
    for d in db["decisions"]:
        lines.append(f"{d['sku']}  {d['title'][:48]}")
        lines.append(f"  {d['action']}: {fmt(d['current_price_cents'])} -> {fmt(d['new_price_cents'])}"
                     f"  floor {fmt(d['floor_price_cents'])}  profit {fmt(d['current_profit_cents'])}"
                     f" -> {fmt(d['new_profit_cents'])} ({d['new_margin_pct']}%)"
                     f"  rank {d['rank_before']} -> {d['rank_after']} of {d['competitors'] + 1}")
        for r in d["reasons"]:
            lines.append(f"    - {r}")
        for e in d["excluded"]:
            lines.append(f"    - ignored competitor {e['seller'] or '?'} at {fmt(e['total_cents'])}: {e['reason']}")
    if db["alerts"]:
        lines += ["", "Alerts:"]
        lines += [f"  [{sev.upper()}] {sku}: {msg}" for sev, sku, msg in db["alerts"]]
    return "\n".join(lines)

def render_markdown(store):
    db = dashboard(store)
    out = ["# eBay Dropshipping Repricer Guard — report", "",
           f"- Listings: **{db['listings']}**",
           f"- Monthly per-unit profit effect at unchanged volume: **{fmt(db['monthly_profit_delta_cents'])}**", "",
           "| SKU | Action | Price | New price | Floor | Profit | Margin | Rank |",
           "|---|---|---|---|---|---|---|---|"]
    for d in db["decisions"]:
        out.append(f"| {d['sku']} | {d['action']} | {fmt(d['current_price_cents'])} | "
                   f"{fmt(d['new_price_cents'])} | {fmt(d['floor_price_cents'])} | "
                   f"{fmt(d['new_profit_cents'])} | {d['new_margin_pct']}% | "
                   f"{d['rank_before']} → {d['rank_after']} |")
    out += ["", "## Why", ""]
    for d in db["decisions"]:
        for r in d["reasons"]:
            out.append(f"- **{d['sku']}**: {r}")
    if db["alerts"]:
        out += ["", "## Alerts", ""] + [f"- [{s.upper()}] **{sku}**: {m}" for s, sku, m in db["alerts"]]
    return "\n".join(out) + "\n"

def render_html(store):
    db = dashboard(store)
    rows = "".join(
        f"<tr><td>{html.escape(d['sku'])}</td><td>{html.escape(d['title'])}</td>"
        f"<td>{d['action']}</td><td>{fmt(d['current_price_cents'])}</td>"
        f"<td><b>{fmt(d['new_price_cents'])}</b></td><td>{fmt(d['floor_price_cents'])}</td>"
        f"<td>{fmt(d['new_profit_cents'])} ({d['new_margin_pct']}%)</td>"
        f"<td>{d['rank_before']} → {d['rank_after']}</td></tr>" for d in db["decisions"])
    al = "".join(f"<li><b>{s.upper()}</b> {html.escape(sku)}: {html.escape(m)}</li>"
                 for s, sku, m in db["alerts"])
    return ("<!doctype html><html><head><meta charset='utf-8'>"
            "<title>Repricer Guard report</title><style>body{font-family:system-ui;margin:2rem}"
            "table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:.4rem .6rem}</style>"
            f"</head><body><h1>eBay Dropshipping Repricer Guard</h1>"
            f"<p>{db['listings']} listings · monthly per-unit profit effect at unchanged volume: "
            f"<b>{fmt(db['monthly_profit_delta_cents'])}</b></p>"
            f"<table><tr><th>SKU</th><th>Title</th><th>Action</th><th>Price</th><th>New</th>"
            f"<th>Floor</th><th>Profit</th><th>Rank</th></tr>{rows}</table>"
            f"<h2>Alerts</h2><ul>{al or '<li>None</li>'}</ul></body></html>")

def decisions_csv(store):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["sku", "title", "action", "current_price", "new_price", "floor_price",
                "current_profit", "new_profit", "new_margin_pct", "cheapest_competitor_total",
                "rank_before", "rank_after", "reasons"])
    for d in evaluate_all(store):
        w.writerow([d["sku"], d["title"], d["action"], d["current_price_cents"] / 100,
                    d["new_price_cents"] / 100, d["floor_price_cents"] / 100,
                    d["current_profit_cents"] / 100, d["new_profit_cents"] / 100,
                    d["new_margin_pct"],
                    (d["cheapest_total_cents"] or 0) / 100, d["rank_before"], d["rank_after"],
                    " ".join(d["reasons"])])
    return buf.getvalue()

def ebay_revise_csv(store):
    """Bulk price-revise file in eBay File Exchange style. Only listings with a
    real price change AND an eBay item ID are included. Always eyeball the file
    before uploading it in Seller Hub > Reports > Uploads."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["*Action(SiteID=US|Country=US|Currency=USD|Version=1193)", "ItemID", "StartPrice"])
    n = 0
    for d in evaluate_all(store):
        item_id = store["listings"][d["sku"]].get("item_id", "")
        if item_id and d["action"] in ("lower", "raise", "raise_to_floor") \
                and d["new_price_cents"] != d["current_price_cents"]:
            w.writerow(["Revise", item_id, f"{d['new_price_cents'] / 100:.2f}"])
            n += 1
    return buf.getvalue(), n

def render_json(store):
    db = dashboard(store)
    return json.dumps({"listings": db["listings"], "actions": db["actions"],
                       "monthly_profit_delta_cents": db["monthly_profit_delta_cents"],
                       "alerts": db["alerts"], "decisions": db["decisions"]}, indent=2)

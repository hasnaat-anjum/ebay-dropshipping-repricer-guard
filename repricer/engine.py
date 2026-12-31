"""The repricing engine: competitor filtering, strategies and hard guardrails.

Core promise: a recommended price NEVER goes below the listing's floor
(minimum profit + minimum margin after eBay fees), no matter how cheap a
competitor gets. When competitors price below your floor, the tool says so
plainly instead of chasing them into a loss.
"""
import statistics
from datetime import datetime, timezone
from .money import profit_cents, margin_pct, floor_price, fmt

STRATEGIES = ("undercut", "match", "within_percent", "premium", "hold")

def listing_floor(listing, settings):
    return floor_price(
        listing.get("shipping_charged_cents", 0), listing["supplier_cost_cents"],
        listing.get("supplier_shipping_cents", 0), listing.get("other_cost_cents", 0),
        listing.get("min_profit_cents", settings["min_profit_cents"]),
        listing.get("min_margin_pct", settings["min_margin_pct"]),
        listing.get("fee_bps", settings["fee_bps"]),
        listing.get("fixed_fee_cents", settings["fixed_fee_cents"]))

def listing_profit(listing, settings, price=None):
    price = listing["price_cents"] if price is None else price
    p = profit_cents(price, listing.get("shipping_charged_cents", 0),
                     listing["supplier_cost_cents"],
                     listing.get("supplier_shipping_cents", 0),
                     listing.get("other_cost_cents", 0),
                     listing.get("fee_bps", settings["fee_bps"]),
                     listing.get("fixed_fee_cents", settings["fixed_fee_cents"]))
    return p, margin_pct(p, price + listing.get("shipping_charged_cents", 0))

def eligible_competitors(listing, competitors, settings):
    """Split competitors into (eligible, excluded-with-reason).
    Compares TOTAL price (item + shipping), because buyers do."""
    own = (settings.get("own_seller") or "").lower()
    rows, excluded = [], []
    for c in competitors:
        if c["sku"] != listing["sku"]:
            continue
        total = c["price_cents"] + c.get("shipping_cents", 0)
        row = dict(c, total_cents=total)
        if own and (c.get("seller") or "").lower() == own:
            excluded.append((row, "your own listing"))
        elif not c.get("in_stock", True):
            excluded.append((row, "out of stock"))
        elif (c.get("condition") or "new").lower() != (listing.get("condition") or "new").lower():
            excluded.append((row, f"different condition ({c.get('condition')})"))
        else:
            rows.append(row)
    # Outlier guard: a $1 listing or a typo'd $999 must not drag your price.
    if len(rows) >= 3:
        med = statistics.median(r["total_cents"] for r in rows)
        kept = []
        for r in rows:
            if r["total_cents"] < 0.5 * med:
                excluded.append((r, "suspiciously cheap vs median (likely wrong item/scam)"))
            elif r["total_cents"] > 2.0 * med:
                excluded.append((r, "far above median (likely a bundle/typo)"))
            else:
                kept.append(r)
        rows = kept
    rows.sort(key=lambda r: r["total_cents"])
    return rows, excluded

def _target_total(listing, cheapest_total, own_total):
    strat = listing.get("strategy", "undercut")
    if strat == "match":
        return cheapest_total
    if strat == "within_percent":
        cap = round(cheapest_total * (1 + listing.get("within_pct", 3.0) / 100))
        return own_total if own_total <= cap else cap
    if strat == "premium":
        return cheapest_total + listing.get("premium_cents", 100)
    if strat == "hold":
        return own_total
    return cheapest_total - listing.get("undercut_cents", 10)  # undercut

def evaluate(listing, competitors, settings, now=None):
    """One listing -> one decision dict. Pure function, fully testable."""
    now = now or datetime.now(timezone.utc)
    ship = listing.get("shipping_charged_cents", 0)
    own_total = listing["price_cents"] + ship
    floor = listing_floor(listing, settings)
    floor_total = floor + ship
    cur_profit, cur_margin = listing_profit(listing, settings)
    elig, excluded = eligible_competitors(listing, competitors, settings)
    d = {"sku": listing["sku"], "title": listing.get("title", ""), "action": "hold",
         "current_price_cents": listing["price_cents"], "new_price_cents": listing["price_cents"],
         "floor_price_cents": floor, "current_profit_cents": cur_profit,
         "current_margin_pct": cur_margin, "new_profit_cents": cur_profit,
         "new_margin_pct": cur_margin, "competitors": len(elig),
         "excluded": [{"seller": r.get("seller", ""), "total_cents": r["total_cents"], "reason": why}
                      for r, why in excluded],
         "cheapest_total_cents": elig[0]["total_cents"] if elig else None,
         "cheapest_seller": elig[0].get("seller", "") if elig else None,
         "rank_before": 1 + sum(1 for r in elig if r["total_cents"] < own_total),
         "rank_after": None, "severity": "info", "reasons": []}

    # Guardrail 1: you are already below your own floor. Fix that first.
    if listing["price_cents"] < floor:
        d.update(action="raise_to_floor", new_price_cents=floor, severity="critical")
        d["reasons"].append(f"current price {fmt(listing['price_cents'])} is below your floor "
                             f"{fmt(floor)} (profit {fmt(cur_profit)}, {cur_margin}% margin) — raise it")
        _finish(d, listing, settings, elig, ship)
        return d

    if not elig:
        d["action"] = "no_competitors"
        d["reasons"].append("no eligible competitors recorded — add competitor prices to reprice")
        _finish(d, listing, settings, elig, ship)
        return d

    cheapest = elig[0]["total_cents"]
    target_total = _target_total(listing, cheapest, own_total)
    target_price = max(99, target_total - ship)

    # Guardrail 2: the floor. Never chase below it.
    if target_price < floor:
        gap = floor_total - cheapest
        # Staying put beats dropping to the floor and STILL losing on price:
        # same rank, less profit if it sells. Floor is reported, not applied.
        d.update(action="at_floor_cannot_compete", new_price_cents=listing["price_cents"],
                 severity="critical" if gap > 0.15 * floor_total else "warning")
        d["reasons"].append(
            f"cheapest competitor total is {fmt(cheapest)} but your floor total is "
            f"{fmt(floor_total)} — matching them would break your minimum profit/margin. "
            f"Keep your price (dropping to the floor still loses), find a cheaper "
            f"supplier, or pause this listing.")
        _finish(d, listing, settings, elig, ship)
        return d

    # Guardrail 3: cap how far one run may move a price.
    max_move = round(listing["price_cents"] * settings["max_change_pct"] / 100)
    capped = min(max(target_price, listing["price_cents"] - max_move),
                 listing["price_cents"] + max_move)
    if capped != target_price:
        d["reasons"].append(f"move capped at {settings['max_change_pct']}% per run "
                             f"({fmt(target_price)} wanted, {fmt(capped)} allowed)")
        target_price = capped

    # Guardrail 4: ignore penny noise.
    if abs(target_price - listing["price_cents"]) < settings["min_change_cents"]:
        d["reasons"].append("already at the strategy price (change below minimum step)")
        _finish(d, listing, settings, elig, ship)
        return d

    # Guardrail 5: cooldown after the last applied change.
    last = listing.get("last_applied_at")
    if last and settings["cooldown_hours"] > 0:
        try:
            last_dt = datetime.fromisoformat(last)
            hours = (now - last_dt).total_seconds() / 3600
            if hours < settings["cooldown_hours"]:
                d.update(action="blocked_cooldown", severity="warning")
                d["reasons"].append(f"price changed {hours:.1f}h ago; cooldown is "
                                     f"{settings['cooldown_hours']}h — wait before moving again")
                d["new_price_cents"] = target_price
                _finish(d, listing, settings, elig, ship)
                return d
        except ValueError:
            pass

    d["new_price_cents"] = target_price
    d["action"] = "lower" if target_price < listing["price_cents"] else "raise"
    strat = listing.get("strategy", "undercut")
    d["reasons"].append(
        f"strategy '{strat}': cheapest competitor {fmt(cheapest)} total "
        f"({d['cheapest_seller'] or 'unknown seller'}), your total {fmt(own_total)} "
        f"-> {fmt(target_price + ship)}")
    if d["action"] == "raise":
        d["reasons"].append("competitors moved up — take the extra margin, do not stay cheap")
    _finish(d, listing, settings, elig, ship)
    return d

def _finish(d, listing, settings, elig, ship):
    p, m = listing_profit(listing, settings, d["new_price_cents"])
    d["new_profit_cents"], d["new_margin_pct"] = p, m
    new_total = d["new_price_cents"] + ship
    d["rank_after"] = 1 + sum(1 for r in elig if r["total_cents"] < new_total)

def evaluate_all(store, now=None):
    return [evaluate(l, store["competitors"], store["settings"], now)
            for l in sorted(store["listings"].values(), key=lambda x: x["sku"])]

def alerts(store, decisions, now=None):
    now = now or datetime.now(timezone.utc)
    out = []
    for d in decisions:
        if d["action"] == "raise_to_floor":
            out.append(("critical", d["sku"], "selling below your floor — raise the price now"))
        elif d["action"] == "at_floor_cannot_compete":
            out.append((d["severity"], d["sku"], "competitors are below your floor — cheaper supplier or pause"))
        elif d["action"] == "no_competitors":
            out.append(("warning", d["sku"], "no competitor prices recorded"))
        elif d["action"] == "blocked_cooldown":
            out.append(("info", d["sku"], "repricing blocked by cooldown"))
    # Stale competitor data quietly makes every decision wrong.
    latest = {}
    for c in store["competitors"]:
        if c.get("observed_at"):
            latest[c["sku"]] = max(latest.get(c["sku"], ""), c["observed_at"])
    for sku, ts in latest.items():
        try:
            age = (now - datetime.fromisoformat(ts)).days
            if age > store["settings"]["stale_days"]:
                out.append(("warning", sku, f"competitor prices are {age} days old — refresh them"))
        except ValueError:
            pass
    order = {"critical": 0, "warning": 1, "info": 2}
    return sorted(out, key=lambda a: (order[a[0]], a[1]))

def simulate(store):
    """Replay competitor snapshots day by day: what WOULD the rules have done?
    Lets you test a strategy on history before trusting it live."""
    settings = store["settings"]
    days = sorted({(c.get("observed_at") or "")[:10] for c in store["competitors"] if c.get("observed_at")})
    virtual = {sku: dict(l) for sku, l in store["listings"].items()}
    rows = []
    for day in days:
        comps = [c for c in store["competitors"] if (c.get("observed_at") or "")[:10] == day]
        # cooldown would block daily replay; simulation ignores it on purpose
        sim_settings = dict(settings, cooldown_hours=0)
        for sku in sorted(virtual):
            d = evaluate(virtual[sku], comps, sim_settings)
            if d["action"] in ("lower", "raise", "raise_to_floor", "at_floor_cannot_compete"):
                rows.append({"date": day, "sku": sku, "action": d["action"],
                             "from_cents": d["current_price_cents"], "to_cents": d["new_price_cents"],
                             "profit_cents": d["new_profit_cents"]})
                virtual[sku]["price_cents"] = d["new_price_cents"]
    return rows

# eBay Dropshipping Repricer Guard

**Reprice against your eBay competitors — without ever repricing yourself into a loss.**

Every dropshipper knows the trap: a competitor drops their price, you match it to stay visible, and after eBay fees and the supplier cost you are selling at a loss without noticing. The repricers that prevent this live inside paid automation suites (AutoDS from ~$26.90/month, Easync from ~$49.99/month, Yaballe from ~$26/month). This is a free, local, open-source repricer with one hard promise:

> **A recommended price never goes below your floor** — the lowest price that still clears your minimum profit *and* your minimum margin after eBay fees. If competitors price below your floor, the tool tells you plainly instead of chasing them.

No account. No API key. No subscription. Python standard library only, your data stays in one local JSON file.

## Who it helps

- eBay dropshippers who reprice by hand in a spreadsheet (or not at all)
- Sellers who have been burned by a competitor price war eating their margin
- Anyone who wants repricing rules they can read, test and simulate before trusting them

## Quick start

```bash
python main.py demo        # load an 8-listing demo store
python main.py evaluate    # see every repricing decision and why
```

The demo covers every situation: undercutting the cheapest rival, matching, holding within a percentage, charging a premium, a listing already below its floor, competitors below the floor, and junk competitor data (your own listing, a used item, a suspiciously cheap outlier) being ignored with reasons. See [`examples/sample-report.md`](examples/sample-report.md).

## Your own store

```bash
# 1. Your guardrails (defaults: min profit $3.00, min margin 15%,
#    max 20% move per run, 12h cooldown between changes)
python main.py settings --own-seller my-store --min-profit 3.00 --min-margin-pct 15

# 2. Add listings (or import a CSV — see examples/listings.csv)
python main.py add-listing --sku LED-STRIP-5M --title "LED Strip Lights 5m" \
    --price 24.99 --supplier-cost 11.50 --strategy undercut --item-id 356123456789

# 3. Record competitor prices you see on eBay (or import examples/competitors.csv)
python main.py add-competitor --sku LED-STRIP-5M --seller bright-deals --price 22.99

# 4. Decide, apply, export
python main.py evaluate                 # decisions + reasons, changes nothing
python main.py apply                    # apply to your local record, starts cooldown
python main.py export-ebay --out revise.csv   # bulk price-revise file for Seller Hub
```

Upload `revise.csv` in Seller Hub → Reports → Uploads. Always eyeball the file first — it only contains listings whose price actually changes and that have an eBay item ID.

## Strategies (per listing)

| Strategy | Behaviour |
|---|---|
| `undercut` | Cheapest competitor total minus your undercut amount (default $0.10) |
| `match` | Exactly the cheapest competitor total |
| `within_percent` | Hold while you are within X% of the cheapest (default 3%); only move when you drift further |
| `premium` | Cheapest total plus a premium (default $1.00) — for faster shipping / better service |
| `hold` | Never move for competitors (the floor guardrail still protects you) |

Comparisons always use **total price (item + shipping)**, because that is what buyers compare.

## Guardrails (always on)

1. **Profit floor** — minimum profit in dollars *and* minimum margin %, after eBay fees (default 13.25% + $0.30 on price + shipping charged, configurable). Exact integer-cent maths; the floor is solved against the real profit function so fee rounding can never push you a cent under.
2. **Below-floor rescue** — if your current price is already under the floor, that is fixed first, before any competitor logic.
3. **Cannot-compete honesty** — if the cheapest competitor is under your floor, you keep your price (dropping to the floor would still lose, just with less profit) and get an alert to find a cheaper supplier or pause the listing.
4. **Junk competitor filtering** — your own listings, out-of-stock rivals, different-condition items, and statistical outliers (suspiciously cheap or bundle-priced vs the median) are ignored, each with a stated reason.
5. **Move cap** — one run can never move a price more than 20% (configurable), so one bad data point cannot wreck a listing.
6. **Cooldown** — after an applied change, a listing rests 12 hours (configurable) instead of flip-flopping.
7. **Penny-noise filter** — changes under $0.05 are ignored.
8. **Stale-data alerts** — competitor prices older than 7 days are flagged, because old data makes every decision wrong quietly.

## Simulate before you trust it

Import competitor prices on different days (the CSV `date` column), then:

```bash
python main.py simulate
```

This replays your snapshot history day by day and shows what the rules *would have done* — test a strategy on real history before it touches a live listing.

## Reports

```bash
python main.py evaluate --format md     # Markdown
python main.py evaluate --format html   # self-contained HTML page
python main.py evaluate --format csv    # spreadsheet-ready
python main.py evaluate --format json   # for your own scripts
python main.py history                  # every applied change, with reasons
```

## CSV import

Header names are matched flexibly (`SKU`/`Item ID`/`Custom Label`, `Supplier Cost`/`Cost`/`Buy Price`, …), bad rows are skipped with a reason instead of failing the import. Templates: [`examples/listings.csv`](examples/listings.csv), [`examples/competitors.csv`](examples/competitors.csv).

## Honest limits

- Competitor prices are recorded by you (by hand or CSV). There is no scraping and no eBay API connection — that is deliberate: no account risk, no API keys, works for every seller.
- The monthly profit figure in reports is the per-unit effect at unchanged volume; the extra sales a better price rank may bring are not modelled or promised.
- Fee defaults are the common most-categories rate. Check your category's rate and set it per listing if it differs.

## Project structure

```
main.py                  entry point
repricer/
  money.py               exact cent maths, eBay fees, floor solver
  engine.py              competitor filtering, strategies, guardrails, simulation
  imports.py             CSV import with header aliases
  reports.py             text/Markdown/HTML/CSV/JSON + eBay revise export
  store.py               atomic local JSON store with backup
  demo.py                8-listing demo covering every decision
  cli.py                 command line interface
tests/                   54 unit tests
examples/                CSV templates + sample report
```

## Tests

```bash
python -m unittest discover -s tests   # 54 tests, all passing
```

## Technologies

Python 3.9+ standard library only. No dependencies, no build step.

## License

MIT — see [LICENSE](LICENSE).

---

Built by [Hasnaat Anjum](https://github.com/hasnaat-anjum) as part of a daily open-source project series for freelancers, sellers and small businesses.

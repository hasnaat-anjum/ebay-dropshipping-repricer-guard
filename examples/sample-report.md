# eBay Dropshipping Repricer Guard — report

- Listings: **8**
- Monthly per-unit profit effect at unchanged volume: **-$203.24**

| SKU | Action | Price | New price | Floor | Profit | Margin | Rank |
|---|---|---|---|---|---|---|---|
| DESK-LAMP | raise_to_floor | $27.99 | $29.69 | $29.69 | $4.46 | 15.02% | 2 → 2 |
| LED-STRIP-5M | lower | $24.99 | $22.89 | $17.06 | $8.06 | 35.21% | 2 → 1 |
| MINI-PROJECTOR | raise | $89.99 | $94.49 | $72.89 | $29.67 | 31.4% | 1 → 2 |
| PET-HAIR-ROLLER | lower | $14.99 | $14.39 | $10.03 | $6.78 | 47.12% | 2 → 1 |
| PHONE-STAND | lower | $18.99 | $17.49 | $12.10 | $7.67 | 43.85% | 2 → 1 |
| TRAVEL-ORGANIZER | hold | $16.99 | $16.99 | $10.83 | $8.34 | 49.09% | 2 → 2 |
| WATER-BOTTLE-1L | at_floor_cannot_compete | $21.99 | $21.99 | $15.10 | $8.98 | 40.84% | 3 → 3 |
| YOGA-MAT-6MM | lower | $32.99 | $30.89 | $22.72 | $10.50 | 33.99% | 3 → 2 |

## Why

- **DESK-LAMP**: current price $27.99 is below your floor $29.69 (profit $2.98, 10.65% margin) — raise it
- **LED-STRIP-5M**: strategy 'undercut': cheapest competitor $22.99 total (bright-deals), your total $24.99 -> $22.89
- **MINI-PROJECTOR**: strategy 'premium': cheapest competitor $92.99 total (tech-bargains), your total $89.99 -> $94.49
- **MINI-PROJECTOR**: competitors moved up — take the extra margin, do not stay cheap
- **PET-HAIR-ROLLER**: strategy 'undercut': cheapest competitor $14.49 total (pet-paradise), your total $14.99 -> $14.39
- **PHONE-STAND**: strategy 'match': cheapest competitor $17.49 total (desk-gear), your total $18.99 -> $17.49
- **TRAVEL-ORGANIZER**: already at the strategy price (change below minimum step)
- **WATER-BOTTLE-1L**: cheapest competitor total is $12.99 but your floor total is $15.10 — matching them would break your minimum profit/margin. Keep your price (dropping to the floor still loses), find a cheaper supplier, or pause this listing.
- **YOGA-MAT-6MM**: strategy 'within_percent': cheapest competitor $29.99 total (fit-store), your total $32.99 -> $30.89

## Alerts

- [CRITICAL] **DESK-LAMP**: selling below your floor — raise the price now
- [WARNING] **WATER-BOTTLE-1L**: competitors are below your floor — cheaper supplier or pause


# HELM — put and spread selection, the redesign (decided 2026-11-28, s167; not built)

*Decided with Russ on 2026-11-28 (s167), from trader practice and the research, checked against HELM's 92 real closed puts.
Nothing here is built. It replaces "quality first" with "income first" and keeps HELM's exits, limits and one put per company
unchanged. It applies to the put list and the spread list alike. Mirror `~/Projects/helm/_records/`.*

## The shape: two screens, then ranking and sizing

**Screen 1 — tickers, no option chains read.** From the shared watchlist (the Book's), the morning volatility read, the Book's
market read and IBKR's borrow status.
- Gates: company size (market cap $10 billion or more; funds by fund assets and volume) · trading volume in the stock · the
  distress floor (Altman Z, a bank/insurer version, credit rating) · no earnings within 10 days (as today) · IV percentile above
  the bar (start near 40; rank and percentile both shown) · the extreme-volatility guard (IV at or above its own 95th percentile
  AND more than 2.5 times the VIX → left off, "extreme volatility") · IBKR's borrow status (hard or unavailable → off).
- Shown and recorded, carried to the line: trend (50- and 200-day) · financial health and its direction · the name's own history
  (how often it fell to a strike like this in 30–60 days, from ten years of prices, against the option's odds) · implied against
  realized (30-day implied vs 20-day realized).
- Applies to all names that day: the market light (below).

**Screen 2 — contracts, chains read only for the names that pass.**
- Gates: 0.25–0.30 delta, 30–60 days (as today) · liquidity at the contract: spread under 10% of the mid (as today) plus open
  interest at the strike at least 500 and at least five times the size suggested · the borrow cost implied by the put and call at
  the strike nearest the money (stocks only): above 5% a year → off.
- Shown: breakeven against support (the nearest swing low below the price from the past six months — a close lower than the 10
  trading days either side, followed by a bounce of at least 5% — plus the 200-day and 52-week low; closes, not intraday) · event
  volatility in that expiry (its implied volatility well above both neighbouring expiries with no earnings to explain it →
  "event volatility in the <month> expiry"; a warning, not a gate).

**Ranking:** premium per dollar of crash budget used = yearly premium ÷ (cash behind the put × that stock's crash share), the
crash share being its worst one-month drop in ten years. Under ten years of history: the larger of its own worst month and the
Book's put crash rate. (Raw yearly return ranked volatility; "yield per unit of realized movement" is the same thing as implied
against realized at a fixed delta, which is not yet proven — so it is not used.)

**Sizing:** the smaller of HELM's limits and the account's (built s167), with each name's crash share in place of the flat 30%
(with the Book, which plans calm/middle/wild put rates), then cut by the market light.

**The market light (the Book's market read, `vix_vs_3m`):** under 0.90 normal · 0.90–1.00 amber, new put sizes a quarter smaller ·
above 1.00 red, half size and spreads preferred. The Book's call is shown beside it. A stale light keeps its last colour.

## Borrow-cost labels (industry securities-lending bands, S&P Global)
General collateral up to 0.35% a year · warm 0.35–1.5% · special above 1.5%. HELM shows the implied cost on every line; amber
1.5–5%; off above 5% or when IBKR says hard/unavailable. Funds: judged only by IBKR's status (fund lending fees run far higher
than stocks'; median about 3.5% a year in one study).

## Quality, decided
HELM's ownership grade (A–F) is not best practice: it measures mostly debt and earnings steadiness, the weakest parts of the
quality evidence; option prices already carry a weak balance sheet; on HELM's record it sorted nothing. For puts and spreads it is
replaced by the distress floor (gate) and financial health (shown) — **only once the size floor, the distress guard and the new
ranking are built; until then the grade stays the floor it is today.** It stays for PMCC longs (held a year or more). Industry
terms used: "quality" (investing), "financial health/strength" (Morningstar, Piotroski), "distress/credit risk" (Altman Z, ratings).

## Promotion
Every shown measure is recorded on every run. One is promoted into the ranking or a gate only if the forward record supports it,
on a rule set before looking (e.g. three months, two or three expiry cycles). Ticker-screen measures are tested without extra
chain reads: the would-be strike is estimated from the morning's implied volatility and the price, then checked against the
stock's path. Thresholds above are starting conventions, on the Reference page.

## Measures considered and where they sit (the 11 from the research)
| # | Measure | Step | Role |
|---|---|---|---|
| 1 | Liquidity | 1 and 2 | Gate |
| 2 | IV rank / percentile | 1 | Gate (percentile), both shown |
| 3 | Implied against realized | 1 | Shown |
| 4 | Events | 1 and 2 | Earnings a gate; event volatility shown |
| 5 | Trend and quality | 1 | Trend shown; quality → distress floor + financial health |
| 6 | Name's own history | 1 | Shown |
| 7 | VIX curve | day | Market light, sets size |
| 8 | Breakeven against support | 2 | Shown |
| 9 | Hard to borrow | 1 and 2 | Gate |
| 10 | Company size | 1 | Gate |
| 11 | Sizing for the tail | rank + size | Crash share drives both |

## Data requested from the Book (documents shared by Russ, 2026-11-28)
"HELM — data requested for the shared watchlist" (https://claude.ai/artifact/F1rAQWAkw7h7UmXKFwB6BV) and "HELM — data requested
from the daily market read" (https://claude.ai/artifact/DicuD2PAq4cP4H1LNu5uKM). Ten years of daily prices per ticker is what the
ranking and sizing depend on; until the Book supplies it, HELM joins `_s122/px/` (to 09-25) with IBKR's year.

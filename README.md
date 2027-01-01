# Paper Bot Lab

**Fake money. Real math.** Parallel paper-trading strategy lanes racing on
Kalshi markets — controlled experiments, calibration over luck. No real
money, no real orders. The Kalshi API key is read-only and cannot trade.

**Live dashboard:** https://timtmpltn.github.io/paper-bot-lab/live.html
(standings push to Supabase every 60s; the page refreshes every 10s)

## The experiment

Every lane starts with $100 fake, max $5/trade, and is never tweaked
mid-race. A new idea spawns a new lane racing the original as control.
Predictions are logged in `LAB_JOURNAL.md` *before* results come in.
Downtime and bugs are recorded, not cleaned up.

**Crypto lanes** (Kalshi 15-minute BTC/ETH/SOL/XRP/DOGE): a digital-option
model (spot vs strike, realized volatility, time left) prices each window;
lanes differ in entry bar and exit rule — Follow, Follow+Hold, Hold 92,
Momentum variants, Quick Exit, Trend Riders, and Longshot controls testing
whether sub-50% bets can ever pay.

**Sports lanes** (NFL/NBA/NHL/NCAAF): fair probabilities from de-vigged
sportsbook moneylines vs Kalshi prices, plus "dumb favorite" control lanes
testing whether blindly betting 72–88% favorites makes money.

## Rules (Tim's system)

- Max **$5 per trade**; sub-50% bets only with strict math backing them
- Entries need **7+ points of edge after fees** (sports: 3–5)
- Passing is free; no chasing, no doubling down
- Judge by **calibration and closing-line value**, not short-run luck
- Paper proof first: ~200+ trades, honest calibration, profit surviving
  fees and downtime, fresh retest — before any real-money conversation

## Files

- `LAB_JOURNAL.md` — hypotheses, predictions, results, downtime, lessons
- `EDUCATION_LOG.md` — Tim's learning log, in bites
- `crypto_multi.py` / `sports_multi.py` — the lane race engines
- `kalshi_auth.py` — read-only API key signing (key never in repo)
- `ws_feed.py` — WebSocket ticker feed (streaming prices)
- `push_standings.py` — standings → Supabase for the live dashboard
- `live.html` — dynamic dashboard (GitHub Pages)
- `make_dashboard.py` — static snapshot dashboard generator
- `bot.py` — original general scanner (arbitrage + watchlist value)

## Architecture

GitHub holds the work: code, journal, clean commit history. Live numbers
live in Supabase, so minute-by-minute updates never spam the repo.
Bots poll Kalshi's authenticated API every 45s; WebSocket feed streaming
alongside, being verified before it drives decisions.

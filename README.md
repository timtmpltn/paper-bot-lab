# Tim's Kalshi Paper-Trading Bot

**No real money. No API key. No orders.** This version only reads Kalshi's
public market data and simulates trades in a fake $100 bankroll.

## Rules baked in (Tim's system)
- Max **$5 per trade** — his own cap from Dec 26, 2026
- Only trades with **5+ points of edge after fees**
- One position per market — no doubling down, no chasing
- Every trade logged (`ledger.json`, `trades.csv`) with price, edge, and result

## The two strategies it scans for
1. **Arbitrage** — YES ask + NO ask under $1.00 after fees. Guaranteed
   profit on paper; in real life these vanish in seconds, which is exactly
   what paper trading will teach us.
2. **Value vs. your number** — you add a market to the watchlist with your
   own fair probability ("I think Oregon is 65%"). The bot only paper-trades
   when Kalshi's price is at least 5 points better than your number after
   fees. The bot can't invent an edge; your judgment is the strategy, the
   bot is just tireless about price and math.

## Commands
```
python3 bot.py scan                          # look, don't trade
python3 bot.py run                           # scan + paper-trade qualifiers
python3 bot.py status                        # bankroll, positions, P/L
python3 bot.py watch TICKER 0.65             # your fair prob for a market
```

## How we'll know if it works
After 50–100 settled paper trades: win rate vs. breakeven, realized ROI,
and whether entries beat the closing price. If paper ROI isn't clearly
positive after fees, real money stays out. If it is, we talk about next
steps then — separately, explicitly, with hard limits.

## Public dashboard
- https://paper-bot-lab-timmy-75a6.vercel.app (Vercel project paper-bot-lab, team timmy-75a6)
- Regenerate + redeploy: python3 make_dashboard.py, then Vercel create_deployment inline index.html, target production.

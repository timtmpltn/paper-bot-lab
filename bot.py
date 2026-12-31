#!/usr/bin/env python3
"""
Kalshi PAPER-trading bot for Tim. No real money, ever, in this version.

What it does:
  1. Reads PUBLIC Kalshi market data (no API key, no account, no orders).
  2. Scans for two things:
     a. Arbitrage: YES ask + NO ask < $1.00 after fees (rare, brief).
     b. Value spots on YOUR watchlist: markets where you wrote down your own
        fair probability, and the market price is at least MIN_EDGE better
        than your number after fees.
  3. "Paper trades" those spots into a fake $100 bankroll, max $5 per trade
     (Tim's own cap), and logs everything to ledger.json / trades.csv.
  4. Marks open paper positions to market and settles them when Kalshi
     reports a result, so we learn whether the strategy actually has an edge.

What it deliberately does NOT do:
  - No API keys, no login, no order placement. Real trading would be a
    separate, explicit decision after paper results prove an edge.

Usage:
  python3 bot.py scan          # one scan, print anything interesting
  python3 bot.py run           # scan + paper-trade qualifying spots
  python3 bot.py status        # bankroll, open positions, P/L
  python3 bot.py watch TICKER FAIR_PROB   # e.g. watch KX... 0.65
"""
import csv
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

BASE = "https://external-api-read.kalshi.com/trade-api/v2"
HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = os.path.join(HERE, "ledger.json")
WATCHLIST = os.path.join(HERE, "watchlist.json")
TRADES_CSV = os.path.join(HERE, "trades.csv")

START_BANKROLL = 100.00   # fake dollars
MAX_STAKE = 5.00          # Tim's cap: $5 or less per prediction
MIN_EDGE = 0.05           # need 5+ points of edge after fees to paper-trade
MAX_SPREAD = 0.10         # skip illiquid markets wider than 10c
TAKE_PROFIT_BID = 0.92    # cash out paper position if bid reaches 92c: lock it
STOP_LOSS_FRACTION = 0.35 # cash out if bid falls to 35% of entry: cut the L
# Fair probabilities come from Twinkle's checked no-vig sportsbook prices,
# NOT Tim's opinions — he asked Twinkle before every real bet he placed.
FEE_RATE = 0.07           # Kalshi taker fee ~= 0.07 * P * (1-P) per contract


def fee_per_contract(price: float) -> float:
    return FEE_RATE * price * (1 - price)


def breakeven(price: float) -> float:
    """Win probability needed to break even buying at `price` incl. fee."""
    return price + fee_per_contract(price)


def fetch(path: str) -> dict:
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "tim-paper-bot/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fnum(market: dict, key: str) -> float:
    try:
        return float(market.get(key) or 0)
    except (TypeError, ValueError):
        return 0.0


def fetch_open_markets(pages: int = 1, watchlist: dict = None) -> list:
    """Watchlist markets fetched directly (1 request each), plus one page of
    the public events feed for arbitrage scanning. Kept deliberately light:
    the unauthenticated public rate limit is shared and easy to exhaust."""
    markets = []
    for ticker in (watchlist or {}):
        m = fetch(f"/markets/{ticker}")["market"]
        if m.get("status") == "active":
            markets.append(m)
        time.sleep(2)
    cursor = ""
    for _ in range(pages):
        q = "/events?limit=100&status=open&with_nested_markets=true"
        if cursor:
            q += "&cursor=" + cursor
        data = fetch(q)
        for ev in data.get("events", []):
            for m in ev.get("markets", []):
                if m.get("mve_collection_ticker"):
                    continue  # skip combo/parlay products
                if m.get("market_type") != "binary":
                    continue
                m["_event_title"] = ev.get("title", "")
                m["_category"] = ev.get("category", "")
                markets.append(m)
        cursor = data.get("cursor") or ""
        if not cursor:
            break
        time.sleep(3)  # be gentle with the public API rate limit
    return markets


def load_json(path, default):
    if os.path.exists(path):
        with open(path) as fh:
            return json.load(fh)
    return default


def save_json(path, obj):
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=2)


def load_ledger():
    return load_json(LEDGER, {"bankroll": START_BANKROLL, "positions": [], "history": []})


def scan(markets, watchlist):
    """Return list of candidate paper trades with the math shown."""
    candidates = []
    for m in markets:
        if "15M" in m.get("ticker", ""):
            continue  # no 15-minute crypto: Tim's history shows no edge there
        yes_ask = fnum(m, "yes_ask_dollars")
        no_ask = fnum(m, "no_ask_dollars")
        yes_bid = fnum(m, "yes_bid_dollars")
        if yes_ask <= 0 or yes_ask >= 1:
            continue
        spread = yes_ask - yes_bid if yes_bid > 0 else 1.0

        # (a) Arbitrage: buy both sides for less than the guaranteed $1.
        if 0 < no_ask < 1:
            total_cost = yes_ask + no_ask + fee_per_contract(yes_ask) + fee_per_contract(no_ask)
            if total_cost < 0.995 and spread <= MAX_SPREAD:
                candidates.append({
                    "kind": "arbitrage", "ticker": m["ticker"],
                    "title": m.get("title") or m.get("_event_title", ""),
                    "side": "both", "price": round(yes_ask + no_ask, 4),
                    "edge": round(1 - total_cost, 4),
                    "note": f"YES {yes_ask:.2f} + NO {no_ask:.2f} + fees = {total_cost:.3f} for a guaranteed $1",
                })

        # (b) Value: only markets Tim put his own fair probability on.
        fair = watchlist.get(m["ticker"])
        if fair is not None and spread <= MAX_SPREAD:
            for side, ask, fair_side in (("yes", yes_ask, fair), ("no", no_ask, 1 - fair)):
                if 0 < ask < 1:
                    edge = fair_side - breakeven(ask)
                    if edge >= MIN_EDGE:
                        candidates.append({
                            "kind": "value", "ticker": m["ticker"],
                            "title": m.get("title") or m.get("_event_title", ""),
                            "side": side, "price": ask,
                            "fair_prob": round(fair_side, 3),
                            "breakeven": round(breakeven(ask), 3),
                            "edge": round(edge, 4),
                            "note": f"your fair {fair_side:.0%} vs breakeven {breakeven(ask):.0%} at {ask:.2f}",
                        })
    return sorted(candidates, key=lambda c: -c["edge"])


def paper_trade(ledger, cand):
    """Simulate a fill at the ask. Returns the position or None if capped out."""
    open_tickers = {p["ticker"] for p in ledger["positions"] if p["status"] == "open"}
    if cand["ticker"] in open_tickers:
        return None  # one paper position per market, no doubling down
    stake = min(MAX_STAKE, ledger["bankroll"])
    if stake < 1.00:
        return None
    if cand["kind"] == "arbitrage":
        contracts = int(stake // cand["price"])
        cost = contracts * cand["price"]
        payout = float(contracts)  # guaranteed $1 per pair
    else:
        contracts = int(stake // (cand["price"] + fee_per_contract(cand["price"])))
        if contracts < 1:
            return None
        cost = contracts * (cand["price"] + fee_per_contract(cand["price"]))
        payout = float(contracts)
    pos = {
        "ticker": cand["ticker"], "title": cand["title"], "kind": cand["kind"],
        "side": cand["side"], "price": cand["price"], "contracts": contracts,
        "cost": round(cost, 2), "payout_if_win": payout,
        "edge_at_entry": cand["edge"], "fair_prob": cand.get("fair_prob"),
        "status": "open",
        "opened_at": datetime.now(timezone.utc).isoformat(),
    }
    ledger["bankroll"] = round(ledger["bankroll"] - cost, 2)
    ledger["positions"].append(pos)
    return pos


def settle(ledger):
    """Settle open positions Kalshi has resolved; mark the rest to market."""
    settled = []
    for pos in ledger["positions"]:
        if pos["status"] != "open":
            continue
        try:
            m = fetch(f"/markets/{pos['ticker']}")["market"]
        except Exception:
            continue
        result = (m.get("result") or "").lower()
        if result in ("yes", "no"):
            won = pos["kind"] == "arbitrage" or pos["side"] == result
            credit = pos["payout_if_win"] if won else 0.0
            ledger["bankroll"] = round(ledger["bankroll"] + credit, 2)
            pos.update(status="settled", result=result, won=won,
                       pnl=round(credit - pos["cost"], 2),
                       settled_at=datetime.now(timezone.utc).isoformat())
            ledger["history"].append(pos)
            settled.append(pos)
        else:
            # mark to market at current bid for the side we hold
            bid_key = "yes_bid_dollars" if pos["side"] == "yes" else "no_bid_dollars"
            bid = fnum(m, bid_key)
            pos["mark_price"] = bid
            # Cash-out rules (Tim: fine cashing out to avoid a worse L):
            # lock profit near certainty, cut a collapsed position, or sell
            # when the market price runs past fair value (edge gone).
            cash_out = (
                pos["kind"] != "arbitrage" and bid > 0 and (
                    bid >= TAKE_PROFIT_BID
                    or bid <= pos["price"] * STOP_LOSS_FRACTION
                    or (pos.get("fair_prob") and bid >= pos["fair_prob"] + 0.03)
                )
            )
            if cash_out:
                credit = round(pos["contracts"] * (bid - fee_per_contract(bid)), 2)
                ledger["bankroll"] = round(ledger["bankroll"] + credit, 2)
                pos.update(status="cashed_out", result="cash_out",
                           won=credit > pos["cost"],
                           pnl=round(credit - pos["cost"], 2),
                           settled_at=datetime.now(timezone.utc).isoformat())
                ledger["history"].append(pos)
                settled.append(pos)
    ledger["positions"] = [p for p in ledger["positions"] if p["status"] == "open"]
    return settled


def write_csv(ledger):
    rows = ledger["history"] + ledger["positions"]
    with open(TRADES_CSV, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ticker", "title", "kind", "side", "price", "contracts",
                    "cost", "payout_if_win", "edge_at_entry", "status", "pnl"])
        for p in rows:
            w.writerow([p["ticker"], p["title"], p["kind"], p["side"], p["price"],
                        p["contracts"], p["cost"], p["payout_if_win"],
                        p["edge_at_entry"], p["status"], p.get("pnl", "")])


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "scan"
    watchlist = load_json(WATCHLIST, {})
    ledger = load_ledger()

    if cmd == "watch":
        ticker, fair = sys.argv[2], float(sys.argv[3])
        assert 0 < fair < 1, "fair probability must be between 0 and 1"
        watchlist[ticker] = fair
        save_json(WATCHLIST, watchlist)
        print(f"Watching {ticker}: your fair probability {fair:.0%}. "
              f"Bot paper-trades only if price beats that by {MIN_EDGE:.0%}+ after fees.")
        return

    if cmd == "status":
        settled = settle(ledger)
        save_json(LEDGER, ledger); write_csv(ledger)
        open_cost = sum(p["cost"] for p in ledger["positions"])
        realized = sum(p.get("pnl", 0) for p in ledger["history"])
        wins = sum(1 for p in ledger["history"] if p.get("won"))
        print(f"Paper bankroll (cash): ${ledger['bankroll']:.2f}  "
              f"in open positions: ${open_cost:.2f}  "
              f"total: ${ledger['bankroll'] + open_cost:.2f} (started ${START_BANKROLL:.0f})")
        print(f"Settled: {len(ledger['history'])} trades, {wins} wins, realized P/L ${realized:+.2f}")
        for p in ledger["positions"]:
            print(f"  OPEN {p['side'].upper()} {p['contracts']}x {p['ticker']} @ {p['price']:.2f} "
                  f"cost ${p['cost']:.2f} pays ${p['payout_if_win']:.2f} — {p['title'][:60]}")
        for p in settled:
            print(f"  SETTLED {'WIN' if p['won'] else 'LOSS'} {p['ticker']} P/L ${p['pnl']:+.2f}")
        return

    try:
        markets = fetch_open_markets(watchlist=watchlist)
    except Exception as e:
        print(f"Scan skipped: Kalshi public data unavailable ({e}). "
              "No paper trade placed; next scheduled scan will try again.")
        return
    candidates = scan(markets, watchlist)
    print(f"Scanned {len(markets)} open markets. "
          f"Watchlist: {len(watchlist)} markets with your fair probabilities.")
    if not candidates:
        print("No arbitrage and no watchlist value spots right now. "
              "That's normal — most of the time the right trade is no trade.")
    for c in candidates[:20]:
        print(f"  [{c['kind']}] {c['ticker']} {c['side'].upper()} @ {c['price']:.2f} "
              f"edge {c['edge']:+.1%} — {c['note']} — {c['title'][:60]}")

    if cmd == "run":
        settle(ledger)
        placed = [p for c in candidates if (p := paper_trade(ledger, c))]
        save_json(LEDGER, ledger); write_csv(ledger)
        for p in placed:
            print(f"PAPER TRADE: {p['side'].upper()} {p['contracts']}x {p['ticker']} "
                  f"@ {p['price']:.2f}, cost ${p['cost']:.2f}, pays ${p['payout_if_win']:.2f}")
        print(f"Paper bankroll now ${ledger['bankroll']:.2f} cash, "
              f"{len(ledger['positions'])} open positions.")


if __name__ == "__main__":
    main()

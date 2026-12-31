#!/usr/bin/env python3
"""BTC 15-minute PAPER test for Tim. No real money, no orders, no account.

Formula: a 15-min up/down contract is a digital option. Fair probability
that BTC finishes above the strike =
    Phi( ln(spot / strike) / (sigma * sqrt(t_remaining)) )
where sigma is realized 1-minute volatility from Coinbase candles and
t_remaining is minutes to close minus 0.5 (settlement averages the final
60 seconds, which dampens late moves).

Trade rule (paper only, v2 Dec 30 after Tim's correction):
  - FOLLOW THE PROBABILITY: only bet the side the model says is more
    likely than not (model p >= 55%). No sub-50% longshots.
  - Enter $5 max only if model probability beats Kalshi's ask by >= 7
    points after fees, price between 50c and 85c, at least 2 minutes left.
  - One entry per 15-minute window max (no churn/re-entry).
  - Jump out at +20% profit on cost (bid reaches 1.2x entry), or cut at
    -40% of entry, or hold to settlement. One position at a time.
  - Logs every decision to btc15_log.csv so we can judge the formula.
"""
import csv
import json
import math
import os
import time
import urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "btc15_log.csv")
STATE = os.path.join(HERE, "btc15_state.json")
KALSHI = "https://external-api-read.kalshi.com/trade-api/v2"
MIN_EDGE = 0.07
MAX_STAKE = 5.00
TAKE_PROFIT = 1.20   # +20% on entry price, per Tim
STOP_LOSS = 0.60      # cut at -40%
FEE_RATE = 0.07


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "tim-paper-bot/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def fee(p):
    return FEE_RATE * p * (1 - p)


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


_vol_cache = {"at": 0.0, "sigma": 0.0012}


def spot_and_vol():
    """Coinbase spot + realized 1-min vol from last hour of candles.
    Vol only refreshes once a minute so 15-second checks stay light."""
    spot = float(get("https://api.coinbase.com/v2/prices/BTC-USD/spot")["data"]["amount"])
    if time.time() - _vol_cache["at"] < 60:
        return spot, _vol_cache["sigma"]
    candles = get("https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=60")
    closes = [c[4] for c in sorted(candles)][:60]
    rets = [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))]
    if len(rets) < 10:
        return spot, 0.0012  # fallback ~0.12%/min
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)
    sigma = max(math.sqrt(var), 0.0004)
    _vol_cache.update(at=time.time(), sigma=sigma)
    return spot, sigma


def current_market():
    data = get(f"{KALSHI}/markets?series_ticker=KXBTC15M&status=open&limit=5")
    now = datetime.now(timezone.utc)
    best = None
    for m in data.get("markets", []):
        close = datetime.fromisoformat(m["close_time"].replace("Z", "+00:00"))
        mins = (close - now).total_seconds() / 60
        if mins > 0.5 and (best is None or mins < best[1]):
            best = (m, mins)
    return best


def log(row):
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(row.keys()))
        if new:
            w.writeheader()
        w.writerow(row)
    print(row, flush=True)


def load_state():
    if os.path.exists(STATE):
        with open(STATE) as fh:
            return json.load(fh)
    return {"bankroll": 100.0, "position": None, "trades": 0, "wins": 0, "pnl": 0.0}


def save_state(s):
    with open(STATE, "w") as fh:
        json.dump(s, fh, indent=2)


def step(state):
    found = current_market()
    if not found:
        return
    m, mins_left = found
    spot, sigma_min = spot_and_vol()
    strike = float(m["floor_strike"])
    t_eff = max(mins_left - 0.5, 0.25)
    z = math.log(spot / strike) / (sigma_min * math.sqrt(t_eff))
    p_yes = phi(z)
    yes_ask, no_ask = float(m["yes_ask_dollars"]), float(m["no_ask_dollars"])
    yes_bid, no_bid = float(m["yes_bid_dollars"]), float(m["no_bid_dollars"])
    now = datetime.now(timezone.utc).isoformat()

    pos = state["position"]
    if pos:
        if pos["ticker"] != m["ticker"]:
            # previous market settled; check result
            try:
                old = get(f"{KALSHI}/markets/{pos['ticker']}")["market"]
                result = (old.get("result") or "").lower()
            except Exception:
                result = ""
            if result in ("yes", "no"):
                credit = pos["contracts"] if pos["side"] == result else 0.0
                pnl = round(credit - pos["cost"], 2)
                state.update(bankroll=round(state["bankroll"] + credit, 2),
                             trades=state["trades"] + 1,
                             wins=state["wins"] + (1 if pnl > 0 else 0),
                             pnl=round(state["pnl"] + pnl, 2), position=None)
                log({"time": now, "event": "settled", "ticker": pos["ticker"],
                     "side": pos["side"], "price": pos["price"], "pnl": pnl,
                     "bankroll": state["bankroll"]})
            save_state(state)
            return
        bid = yes_bid if pos["side"] == "yes" else no_bid
        if bid >= pos["price"] * TAKE_PROFIT or bid <= pos["price"] * STOP_LOSS:
            credit = round(pos["contracts"] * (bid - fee(bid)), 2)
            pnl = round(credit - pos["cost"], 2)
            state.update(bankroll=round(state["bankroll"] + credit, 2),
                         trades=state["trades"] + 1,
                         wins=state["wins"] + (1 if pnl > 0 else 0),
                         pnl=round(state["pnl"] + pnl, 2), position=None)
            log({"time": now, "event": "cash_out", "ticker": pos["ticker"],
                 "side": pos["side"], "price": bid, "pnl": pnl,
                 "bankroll": state["bankroll"]})
            save_state(state)
        return

    # No position: follow the probability. Only the likely side (p>=55%),
    # only with real edge after fees, one entry per window.
    if state.get("last_entry_ticker") == m["ticker"]:
        return
    for side, ask, p in (("yes", yes_ask, p_yes), ("no", no_ask, 1 - p_yes)):
        edge = p - (ask + fee(ask))
        if p >= 0.55 and 0.50 <= ask <= 0.85 and mins_left >= 2 and edge >= MIN_EDGE:
            contracts = int(MAX_STAKE // (ask + fee(ask)))
            if contracts < 1:
                continue
            cost = round(contracts * (ask + fee(ask)), 2)
            state["bankroll"] = round(state["bankroll"] - cost, 2)
            state["last_entry_ticker"] = m["ticker"]
            state["position"] = {"ticker": m["ticker"], "side": side, "price": ask,
                                 "contracts": contracts, "cost": cost,
                                 "model_p": round(p, 3), "edge": round(edge, 3)}
            log({"time": now, "event": "enter", "ticker": m["ticker"], "side": side,
                 "price": ask, "pnl": "", "bankroll": state["bankroll"],
                 "model_p": round(p, 3), "edge": round(edge, 3),
                 "spot": spot, "strike": strike, "mins_left": round(mins_left, 1)})
            save_state(state)
            return
    log({"time": now, "event": "pass", "ticker": m["ticker"], "side": "",
         "price": yes_ask, "pnl": "", "bankroll": state["bankroll"],
         "model_p": round(p_yes, 3), "edge": round(p_yes - (yes_ask + fee(yes_ask)), 3),
         "spot": spot, "strike": strike, "mins_left": round(mins_left, 1)})


if __name__ == "__main__":
    import sys
    minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 0
    state = load_state()
    if minutes <= 0:
        step(state)
    else:
        end = time.time() + minutes * 60
        while time.time() < end:
            try:
                step(state)
            except Exception as e:
                print(f"step error: {e}", flush=True)
            time.sleep(15)
        print(f"DONE bankroll=${state['bankroll']} trades={state['trades']} "
              f"wins={state['wins']} pnl={state['pnl']}", flush=True)

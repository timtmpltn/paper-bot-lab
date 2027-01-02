#!/usr/bin/env python3
"""Crypto 15-min PAPER multi-variant, multi-coin. No real money/orders.
Coins: BTC ETH SOL XRP DOGE (Kalshi KX<COIN>15M, Coinbase spot/vol).
Four variants share one feed, $100 fake each (carried from BTC race),
$5 max/trade, one entry per coin per window, max 5 open (one per coin):
  follow / longshot / long_strict / follow_hold (same rules as btc15_multi)
"""
import csv, json, math, os, sys, time
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from btc15 import phi, fee, get, KALSHI

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "crypto_multi_state.json")
LOG = os.path.join(HERE, "crypto_multi_log.csv")
CAL = os.path.join(HERE, "crypto_calibration.csv")
_snapped = set()
MAX_STAKE = 5.00
COINS = ["BTC", "ETH", "SOL", "XRP", "DOGE"]
VARIANTS = {
    "follow":      dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=1.20, sl=0.60),
    "longshot":    dict(pmin=0.0,  pmax=0.50, amin=0.15, amax=0.49, edge=0.07, tp=1.20, sl=0.60),
    "long_strict": dict(pmin=0.35, pmax=0.50, amin=0.15, amax=0.49, edge=0.12, tp=1.20, sl=0.60),
    "follow_hold": dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=None, sl=None),
    # Tim's momentum-harvest lane: same entries as follow, but exit when the
    # bid overruns model probability by 3+ pts (sell into overreaction),
    # keep the -40% cut. No fixed +20%.
    "momentum_exit": dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=None, sl=0.60, fade=0.03),
    # Tim Dec 30: "if we had cashed out sooner" — same entries, +10% exit.
    "quick_exit":  dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=1.10, sl=0.60),
    # Tim Dec 30: momentum exit capped at +10% — whichever fires first.
    "momentum_quick": dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=1.10, sl=0.60, fade=0.03),
    # Momentum Smart (Tim-approved Dec 30): sell at fair value (model-2pts),
    # spike rule, trailing lock (up +10% -> never give back below +5%), -40% floor.
    "momentum_smart": dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=None, sl=0.60, fade=0.03, smart=True),
    # Trend Rider (Tim Dec 30): Follow entries/exits + regime filter.
    # Only trades when last-hour efficiency ratio >= 0.35 (trending, not chop).
    "trend_rider": dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=1.20, sl=0.60, trend_min=0.35),
    # Tim Dec 30: 0.35 sat out everything (live scores 0.22-0.39); looser lane
    "trend_rider_loose": dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=1.20, sl=0.60, trend_min=0.20),
    # Hold 92 (Tim Dec 31): Follow entries, NO stop-loss, sell only at 92c bid.
    # Tests whether late insurance is worth giving up 8c of upside.
    "hold_92": dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=None, sl=None, lock=0.92),
    # Coin Lab (Tim Jan 1): single-coin Follow+Hold clones, fresh $100 each.
    # Tests thinness theory: DOGE-only should profit, BTC-only flat/lose.
    "coin_btc":  dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=None, sl=None, coin="BTC"),
    "coin_eth":  dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=None, sl=None, coin="ETH"),
    "coin_sol":  dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=None, sl=None, coin="SOL"),
    "coin_xrp":  dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=None, sl=None, coin="XRP"),
    "coin_doge": dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.07, tp=None, sl=None, coin="DOGE"),
}
_vol = {}
_trend = {}


def spot_and_vol(coin):
    spot = float(get(f"https://api.coinbase.com/v2/prices/{coin}-USD/spot")["data"]["amount"])
    c = _vol.get(coin)
    if c and time.time() - c[0] < 60:
        return spot, c[1]
    candles = get(f"https://api.exchange.coinbase.com/products/{coin}-USD/candles?granularity=60")
    closes = [x[4] for x in sorted(candles)][:60]
    rets = [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes))]
    if len(rets) < 10:
        return spot, 0.0012
    mean = sum(rets) / len(rets)
    sigma = max(math.sqrt(sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)), 0.0004)
    _vol[coin] = (time.time(), sigma)
    recent = closes[-60:] if len(closes) >= 60 else closes
    path = sum(abs(recent[i] - recent[i-1]) for i in range(1, len(recent)))
    _trend[coin] = abs(recent[-1] - recent[0]) / path if path > 0 else 0.0
    return spot, sigma


_batch = {"at": 0, "markets": {}}
def current_market(coin):
    """One batched Kalshi call for all 5 coins (was 5 calls). Tickers are
    predictable: KX<COIN>15M-<close YYMONDDHHMM>-<MM> in UTC."""
    now = datetime.now(timezone.utc)
    if time.time() - _batch["at"] > 20:
        from datetime import timedelta
        from zoneinfo import ZoneInfo
        et = now.astimezone(ZoneInfo("America/New_York"))  # ticker stamps are ET
        tickers = []
        for add in (0, 15):
            close = et.replace(second=0, microsecond=0) + timedelta(
                minutes=(15 - et.minute % 15) + add)
            stamp = close.strftime("%y%b%d%H%M").upper()
            tickers += [f"KX{c}15M-{stamp}-{close:%M}" for c in COINS]
        try:
            # Authenticated read (Dec 31): proper rate budget, no anon blocks.
            from kalshi_auth import signed_get
            data = signed_get(f"/trade-api/v2/markets?tickers={','.join(tickers)}")
            _batch["markets"] = {m["ticker"]: m for m in data.get("markets", [])}
            _batch["at"] = time.time()
        except Exception:
            if not _batch["markets"]:
                raise
    best = None
    for m in _batch["markets"].values():
        if not m["ticker"].startswith(f"KX{coin}15M"):
            continue
        close = datetime.fromisoformat(m["close_time"].replace("Z", "+00:00"))
        mins = (close - now).total_seconds() / 60
        if mins > 0.5 and (best is None or mins < best[1]):
            best = (m, mins)
    return best


def load():
    if os.path.exists(STATE):
        state = json.load(open(STATE))
        for k in VARIANTS:
            state.setdefault(k, {"bankroll": 100.0, "positions": [], "trades": 0,
                                 "wins": 0, "pnl": 0.0, "entered": []})
        return state
    # migrate BTC race state
    old_path = os.path.join(HERE, "btc15_multi_state.json")
    if os.path.exists(old_path):
        old = json.load(open(old_path))
        state = {}
        for k, v in old.items():
            pos = [dict(v["position"], coin="BTC")] if v.get("position") else []
            state[k] = {"bankroll": v["bankroll"], "positions": pos,
                        "trades": v["trades"], "wins": v["wins"], "pnl": v["pnl"],
                        "entered": [v["last_entry_ticker"]] if v.get("last_entry_ticker") else []}
        return state
    return {k: {"bankroll": 100.0, "positions": [], "trades": 0, "wins": 0,
                "pnl": 0.0, "entered": []} for k in VARIANTS}


def save(s):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(s, fh, indent=2)
    os.replace(tmp, STATE)  # atomic: kill mid-save can't corrupt state


def log(row):
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(row.keys()))
        if new:
            w.writeheader()
        w.writerow(row)
    print(row, flush=True)


def close(st, name, pos, price, credit, now, event):
    pnl = round(credit - pos["cost"], 2)
    st.update(bankroll=round(st["bankroll"] + credit, 2), trades=st["trades"] + 1,
              wins=st["wins"] + (1 if pnl > 0 else 0),
              pnl=round(st["pnl"] + pnl, 2))
    log({"time": now, "variant": name, "event": event, "coin": pos["coin"],
         "ticker": pos["ticker"], "side": pos["side"], "price": price,
         "pnl": pnl, "bankroll": st["bankroll"]})


def step(state):
    now = datetime.now(timezone.utc).isoformat()
    for coin in COINS:
        try:
            found = current_market(coin)
            if not found:
                continue
            m, mins_left = found
            spot, sigma = spot_and_vol(coin)
        except Exception as e:
            print(f"{coin} feed error: {e}", flush=True)
            time.sleep(60)
            continue
        strike = float(m["floor_strike"])
        t_eff = max(mins_left - 0.5, 0.25)
        p_yes = phi(math.log(spot / strike) / (sigma * math.sqrt(t_eff)))
        # calibration snapshot once per coin-window (~7 min left): model vs
        # market, settled later. 5 coins x 4/hr = 20 samples/hr even when
        # no lane trades.
        if 6 < mins_left < 8 and m["ticker"] not in _snapped:
            if len(_snapped) > 500:
                _snapped.clear()
            _snapped.add(m["ticker"])
            new = not os.path.exists(CAL)
            with open(CAL, "a", newline="") as fh:
                w = csv.writer(fh)
                if new:
                    w.writerow(["time", "coin", "ticker", "model_p_yes",
                                "yes_ask", "yes_bid", "spot", "strike", "mins_left"])
                w.writerow([now, coin, m["ticker"], round(p_yes, 4),
                            m["yes_ask_dollars"], m["yes_bid_dollars"],
                            spot, strike, round(mins_left, 1)])
        asks = {"yes": float(m["yes_ask_dollars"]), "no": float(m["no_ask_dollars"])}
        bids = {"yes": float(m["yes_bid_dollars"]), "no": float(m["no_bid_dollars"])}
        probs = {"yes": p_yes, "no": 1 - p_yes}
        for name, cfg in VARIANTS.items():
            st = state[name]
            still = []
            for pos in st["positions"]:
                if pos["coin"] != coin:
                    still.append(pos)
                    continue
                if pos["ticker"] != m["ticker"]:
                    try:
                        result = (get(f"{KALSHI}/markets/{pos['ticker']}")["market"].get("result") or "").lower()
                    except Exception:
                        result = ""
                    if result in ("yes", "no"):
                        credit = pos["contracts"] if pos["side"] == result else 0.0
                        close(st, name, pos, 1.0 if pos["side"] == result else 0.0, credit, now, "settled")
                    else:
                        still.append(pos)
                    continue
                bid = bids[pos["side"]]
                fade_hit = cfg.get("fade") and bid >= probs[pos["side"]] + cfg["fade"] and bid > pos["price"]
                smart_hit = False
                if cfg.get("smart"):
                    pos["peak"] = max(pos.get("peak", pos["price"]), bid)
                    fair_hit = bid >= probs[pos["side"]] - 0.02 and bid > pos["price"] * 1.03
                    trail_hit = pos["peak"] >= pos["price"] * 1.10 and bid <= pos["price"] * 1.05
                    smart_hit = fair_hit or trail_hit
                lock_hit = cfg.get("lock") and bid >= cfg["lock"]
                if smart_hit or fade_hit or lock_hit or (cfg["sl"] and bid <= pos["price"] * cfg["sl"]) or (cfg["tp"] and bid >= pos["price"] * cfg["tp"]):
                    credit = round(pos["contracts"] * (bid - fee(bid)), 2)
                    close(st, name, pos, bid, credit, now, "cash_out")
                else:
                    still.append(pos)
            st["positions"] = still
            # entry
            if cfg.get("coin") and cfg["coin"] != coin:
                continue
            if cfg.get("trend_min") and _trend.get(coin, 0) < cfg["trend_min"]:
                continue
            if (m["ticker"] in st["entered"] or mins_left < 2
                    or any(p["coin"] == coin for p in st["positions"])
                    or st["bankroll"] < MAX_STAKE):
                continue
            for side in ("yes", "no"):
                ask, p = asks[side], probs[side]
                edge = p - (ask + fee(ask))
                if (cfg["pmin"] <= p < cfg["pmax"] and cfg["amin"] <= ask <= cfg["amax"]
                        and edge >= cfg["edge"]):
                    contracts = int(MAX_STAKE // (ask + fee(ask)))
                    if contracts < 1:
                        continue
                    cost = round(contracts * (ask + fee(ask)), 2)
                    st["bankroll"] = round(st["bankroll"] - cost, 2)
                    st["entered"] = (st["entered"] + [m["ticker"]])[-100:]
                    st["positions"].append(
                        {"coin": coin, "ticker": m["ticker"], "side": side,
                         "price": ask, "contracts": contracts, "cost": cost,
                         "model_p": round(p, 3), "edge": round(edge, 3)})
                    log({"time": now, "variant": name, "event": "enter",
                         "coin": coin, "ticker": m["ticker"], "side": side,
                         "price": ask, "pnl": "", "bankroll": st["bankroll"]})
                    break
        time.sleep(1)
    save(state)


if __name__ == "__main__":
    minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 0
    if minutes > 0:  # lock BEFORE load/save: a duplicate must not touch state
        from single_instance import acquire
        acquire("crypto_multi")
    state = load()
    save(state)
    if minutes <= 0:
        step(state)
        print(json.dumps(state, indent=2))
    else:
        end = time.time() + minutes * 60
        while time.time() < end:
            try:
                step(state)
            except Exception as e:
                print(f"step error: {e}", flush=True)
                time.sleep(60)
            time.sleep(45)
        for k, v in state.items():
            print(f"DONE {k} bankroll=${v['bankroll']} trades={v['trades']} "
                  f"wins={v['wins']} pnl={v['pnl']} open={len(v['positions'])}", flush=True)

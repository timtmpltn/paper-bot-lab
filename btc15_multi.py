#!/usr/bin/env python3
"""BTC 15-min PAPER multi-variant test. No real money/orders/account.
Four strategies share one market feed, $100 fake bankroll each:
  follow      p>=55%, ask 50-85c, edge>=7, +20% TP / -40% SL, 1/window
  longshot    p<50%,  ask 15-49c, edge>=7, +20% TP / -40% SL, 1/window
  long_strict p 35-49%, ask 15-49c, edge>=12, +20% TP / -40% SL, 1/window
  follow_hold p>=55%, ask 50-85c, edge>=7, hold to settlement, 1/window
"""
import csv, json, math, os, sys, time
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from btc15 import current_market, spot_and_vol, phi, fee, get, KALSHI

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "btc15_multi_state.json")
LOG = os.path.join(HERE, "btc15_multi_log.csv")
MAX_STAKE = 5.00

VARIANTS = {
    "follow":      dict(pmin=0.55, pmax=1.0,  amin=0.50, amax=0.85, edge=0.07, tp=1.20, sl=0.60),
    "longshot":    dict(pmin=0.0,  pmax=0.50, amin=0.15, amax=0.49, edge=0.07, tp=1.20, sl=0.60),
    "long_strict": dict(pmin=0.35, pmax=0.50, amin=0.15, amax=0.49, edge=0.12, tp=1.20, sl=0.60),
    "follow_hold": dict(pmin=0.55, pmax=1.0,  amin=0.50, amax=0.85, edge=0.07, tp=None, sl=None),
}


def load():
    if os.path.exists(STATE):
        return json.load(open(STATE))
    return {k: {"bankroll": 100.0, "position": None, "trades": 0, "wins": 0,
                "pnl": 0.0, "last_entry_ticker": None} for k in VARIANTS}


def save(s):
    json.dump(s, open(STATE, "w"), indent=2)


def log(row):
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(row.keys()))
        if new:
            w.writeheader()
        w.writerow(row)
    print(row, flush=True)


def close(st, name, ticker, side, price, credit, cost, now, event):
    pnl = round(credit - cost, 2)
    st.update(bankroll=round(st["bankroll"] + credit, 2), trades=st["trades"] + 1,
              wins=st["wins"] + (1 if pnl > 0 else 0),
              pnl=round(st["pnl"] + pnl, 2), position=None)
    log({"time": now, "variant": name, "event": event, "ticker": ticker,
         "side": side, "price": price, "pnl": pnl, "bankroll": st["bankroll"]})


def step(state):
    found = current_market()
    if not found:
        return
    m, mins_left = found
    spot, sigma = spot_and_vol()
    strike = float(m["floor_strike"])
    t_eff = max(mins_left - 0.5, 0.25)
    p_yes = phi(math.log(spot / strike) / (sigma * math.sqrt(t_eff)))
    asks = {"yes": float(m["yes_ask_dollars"]), "no": float(m["no_ask_dollars"])}
    bids = {"yes": float(m["yes_bid_dollars"]), "no": float(m["no_bid_dollars"])}
    probs = {"yes": p_yes, "no": 1 - p_yes}
    now = datetime.now(timezone.utc).isoformat()

    for name, cfg in VARIANTS.items():
        st = state[name]
        pos = st["position"]
        if pos:
            if pos["ticker"] != m["ticker"]:
                try:
                    result = (get(f"{KALSHI}/markets/{pos['ticker']}")["market"].get("result") or "").lower()
                except Exception:
                    result = ""
                if result in ("yes", "no"):
                    credit = pos["contracts"] if pos["side"] == result else 0.0
                    close(st, name, pos["ticker"], pos["side"], pos["price"],
                          credit, pos["cost"], now, "settled")
                continue
            bid = bids[pos["side"]]
            if cfg["tp"] and (bid >= pos["price"] * cfg["tp"] or bid <= pos["price"] * cfg["sl"]):
                credit = round(pos["contracts"] * (bid - fee(bid)), 2)
                close(st, name, pos["ticker"], pos["side"], bid, credit,
                      pos["cost"], now, "cash_out")
            continue
        if st.get("last_entry_ticker") == m["ticker"] or mins_left < 2:
            continue
        for side in ("yes", "no"):
            ask, p = asks[side], probs[side]
            edge = p - (ask + fee(ask))
            if cfg["pmin"] <= p < cfg["pmax"] or (cfg["pmax"] == 1.0 and p >= cfg["pmin"]):
                if cfg["amin"] <= ask <= cfg["amax"] and edge >= cfg["edge"]:
                    contracts = int(MAX_STAKE // (ask + fee(ask)))
                    if contracts < 1:
                        continue
                    cost = round(contracts * (ask + fee(ask)), 2)
                    st["bankroll"] = round(st["bankroll"] - cost, 2)
                    st["last_entry_ticker"] = m["ticker"]
                    st["position"] = {"ticker": m["ticker"], "side": side, "price": ask,
                                      "contracts": contracts, "cost": cost,
                                      "model_p": round(p, 3), "edge": round(edge, 3)}
                    log({"time": now, "variant": name, "event": "enter",
                         "ticker": m["ticker"], "side": side, "price": ask,
                         "pnl": "", "bankroll": st["bankroll"]})
                    break
    save(state)


if __name__ == "__main__":
    minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 0
    state = load()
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
            time.sleep(15)
        for k, v in state.items():
            print(f"DONE {k} bankroll=${v['bankroll']} trades={v['trades']} "
                  f"wins={v['wins']} pnl={v['pnl']}", flush=True)

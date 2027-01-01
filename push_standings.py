#!/usr/bin/env python3
"""Push live standings JSON to Supabase every 15s (dynamic dashboard feed).
Publishable key is public by design; RLS allows anon upsert on standings only.

Payload: per-lane equity/cash/wins/trades/open/positions, recent trades,
per-lane trade history (last 40/lane, for dashboard bottom bars), and
per-section equity series anchored so each graph ends at current equity.
"""
import csv, json, os, time, urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "https://unvpxhwgwyolrlovtvtf.supabase.co/rest/v1/standings"
KEY = "sb_publishable_thPqNM43ROvilbmix3Mazg_RpniNkTa"
SECTIONS = (("crypto", "crypto_multi_state.json", "crypto_multi_log.csv"),
            ("sports", "sports_multi_state.json", "sports_multi_log.csv"))

def read_rows(fname):
    p = os.path.join(HERE, fname)
    if not os.path.exists(p):
        return []
    with open(p, newline="") as f:
        return list(csv.DictReader(f))

def format_row(r, entries):
    price = float(r["price"])
    # old settle rows logged price 0.0 on wins; derive from pnl sign
    if r["event"] == "settled" and r.get("pnl") and float(r["pnl"]) > 0 and price == 0:
        price = 1.0
    return {"time": r["time"][5:10] + " " + r["time"][11:19],
            "variant": r["variant"], "coin": r.get("coin", ""),
            "label": r.get("label", ""), "ticker": r.get("ticker", ""),
            "event": r["event"], "side": r.get("side", ""),
            "price": price, "entry": entries.get((r["variant"], r["ticker"])),
            "pnl": r.get("pnl") or None}

def entries_map(rows):
    return {(r["variant"], r["ticker"]): float(r["price"])
            for r in rows if r["event"] == "enter"}

def recent(rows, limit=25):
    entries = entries_map(rows)
    return [format_row(r, entries) for r in reversed(rows[-limit:])]

def lane_trades(rows, limit=40):
    entries = entries_map(rows)
    out = {}
    for r in rows:
        out.setdefault(r["variant"], []).append(r)
    return {lane: [format_row(r, entries) for r in reversed(rs[-limit:])]
            for lane, rs in out.items()}

def series(rows, equities):
    """Realized-P/L curve per lane, shifted so it ends at current equity.
    Lanes carried over from the earlier BTC race have log history starting
    mid-bankroll; the shift makes graph end == displayed equity and the
    graph start == bankroll when this log began."""
    out = {}
    for r in rows:
        if r.get("pnl"):
            s = out.setdefault(r["variant"], [100.0])
            s.append(round(s[-1] + float(r["pnl"]), 2))
    for lane, eq in equities.items():
        s = out.get(lane)
        if s:
            shift = round(eq - s[-1], 2)
            if shift:
                out[lane] = [round(p + shift, 2) for p in s]
        else:
            out[lane] = [100.0, round(eq, 2)]
    return out

def snapshot():
    out = {"generated_at": datetime.now(timezone.utc).isoformat(),
           "crypto": {}, "sports": {}, "lane_trades": {}}
    for name, state_fname, log_fname in SECTIONS:
        try:
            with open(os.path.join(HERE, state_fname)) as f:
                state = json.load(f)
        except Exception:
            state = {}
        equities = {}
        for lane, v in state.items():
            equity = v["bankroll"] + sum(p.get("cost", 0) for p in v.get("positions", []))
            equities[lane] = round(equity, 2)
            out[name][lane] = {
                "equity": round(equity, 2), "cash": round(v["bankroll"], 2),
                "wins": v.get("wins", 0), "trades": v.get("trades", 0),
                "open": len(v.get("positions", [])),
                "positions": v.get("positions", []),
            }
        rows = read_rows(log_fname)
        out["recent_" + name] = recent(rows)
        out["lane_trades"][name] = lane_trades(rows)
        out["series_" + name] = series(rows, equities)
    out["series"] = out["series_crypto"]  # back-compat alias
    return out

def push():
    body = json.dumps([{"id": 1, "data": snapshot(),
                        "updated_at": datetime.now(timezone.utc).isoformat()}]).encode()
    req = urllib.request.Request(URL, data=body, method="POST", headers={
        "apikey": KEY, "Authorization": f"Bearer {KEY}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    })
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status

if __name__ == "__main__":
    while True:
        try:
            print("pushed", push(), flush=True)
        except Exception as e:
            print("push error:", e, flush=True)
        time.sleep(15)

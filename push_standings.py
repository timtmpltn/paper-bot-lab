#!/usr/bin/env python3
"""Push live standings JSON to Supabase every 15s (dynamic dashboard feed).
Publishable key is public by design; RLS allows anon upsert on standings only.
"""
import csv, json, os, time, urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "https://unvpxhwgwyolrlovtvtf.supabase.co/rest/v1/standings"
KEY = "sb_publishable_thPqNM43ROvilbmix3Mazg_RpniNkTa"

def snapshot():
    out = {"generated_at": datetime.now(timezone.utc).isoformat(), "crypto": {}, "sports": {}}
    for name, fname in (("crypto", "crypto_multi_state.json"), ("sports", "sports_multi_state.json")):
        try:
            state = json.load(open(os.path.join(HERE, fname)))
        except Exception:
            continue
        for lane, v in state.items():
            equity = v["bankroll"] + sum(p.get("cost", 0) for p in v.get("positions", []))
            out[name][lane] = {
                "equity": round(equity, 2), "cash": round(v["bankroll"], 2),
                "wins": v.get("wins", 0), "trades": v.get("trades", 0),
                "open": len(v.get("positions", [])),
                "positions": v.get("positions", []),
            }
    out["recent_crypto"] = recent("crypto_multi_log.csv")
    out["recent_sports"] = recent("sports_multi_log.csv")
    out["series"] = {**series("crypto_multi_log.csv"), **series("sports_multi_log.csv")}
    return out

def recent(fname, limit=25):
    p = os.path.join(HERE, fname)
    if not os.path.exists(p): return []
    rows = list(csv.DictReader(open(p)))
    entries = {}
    for r in rows:
        if r["event"] == "enter":
            entries[(r["variant"], r["ticker"])] = float(r["price"])
    out = []
    for r in reversed(rows[-limit:]):
        e = entries.get((r["variant"], r["ticker"]))
        price = float(r["price"])
        # old settle rows logged price 0.0 on wins; derive from pnl sign
        if r["event"] == "settled" and r.get("pnl") and float(r["pnl"]) > 0 and price == 0:
            price = 1.0
        out.append({"time": r["time"][11:19], "variant": r["variant"],
                    "coin": r.get("coin", ""), "event": r["event"],
                    "side": r.get("side", ""), "price": price,
                    "entry": e, "pnl": r.get("pnl") or None})
    return out

def series(fname):
    p = os.path.join(HERE, fname)
    if not os.path.exists(p): return {}
    out = {}
    for r in csv.DictReader(open(p)):
        if r.get("pnl"):
            s = out.setdefault(r["variant"], [100.0])
            s.append(round(s[-1] + float(r["pnl"]), 2))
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

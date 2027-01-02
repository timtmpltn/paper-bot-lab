#!/usr/bin/env python3
"""Push live standings JSON to Supabase every 15s (dynamic dashboard feed).
Publishable key is public by design; RLS allows anon upsert on standings only.

Payload: per-lane equity/cash/wins/trades/open/positions, recent trades,
per-lane trade history (last 40/lane, for dashboard bottom bars), and
per-section equity series anchored so each graph ends at current equity.
"""
import csv, json, os, time, urllib.request
from collections import defaultdict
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
        rows = list(csv.DictReader(f))
    return dedupe_rows(rows)

def dedupe_rows(rows):
    """Drop duplicate-process log rows (2027-01-01 audit: 312 extra rows in
    crypto log from supervisor-race duplicates; raw logs stay untouched).
    A lane enters/closes a ticker at most once, so (variant, ticker, event)
    is unique; keep the LAST copy — state kept the last writer's version
    (5 cash_outs differ, state matches keep-last exactly). Calibration
    snapshots are unique per ticker; keep the FIRST."""
    if not rows:
        return rows
    if "variant" in rows[0]:
        seen, out = {}, []
        for r in rows:
            k = (r["variant"], r["ticker"], r["event"])
            if k in seen:
                out[seen[k]] = None  # superseded by later copy
            seen[k] = len(out)
            out.append(r)
        return [r for r in out if r is not None]
    if "model_p_yes" in rows[0]:
        seen, out = set(), []
        for r in rows:
            if r["ticker"] in seen:
                continue
            seen.add(r["ticker"])
            out.append(r)
        return out
    return rows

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

MAIN_CRYPTO = ["follow", "longshot", "long_strict", "follow_hold",
               "momentum_exit", "quick_exit", "momentum_quick",
               "momentum_smart", "trend_rider", "trend_rider_loose", "hold_92"]
COINS = ["BTC", "ETH", "SOL", "XRP", "DOGE"]

def insights(crypto_state, sports_state, equities):
    rows = read_rows("crypto_multi_log.csv")
    srows = read_rows("sports_multi_log.csv")
    # --- calibration: snapshot model% vs settled outcome ---
    outcome = {}
    for r in rows:
        if r["event"] == "settled":
            outcome[r["ticker"]] = (r["side"] == "yes") == (float(r["price"]) == 1.0)
    buckets = defaultdict(lambda: [0, 0, 0.0, 0.0])
    matched = 0
    for r in read_rows("crypto_calibration.csv"):
        if r["ticker"] not in outcome:
            continue
        p = float(r["model_p_yes"])
        b = buckets[int(min(p, 0.999) * 10) * 10]
        b[0] += 1; b[1] += outcome[r["ticker"]]
        b[2] += p; b[3] += float(r["yes_ask"]); matched += 1
    calibration = [{"bucket": k, "n": c, "model": round(sp / c, 3),
                    "actual": round(w / c, 3), "market": round(sa / c, 3)}
                   for k, (c, w, sp, sa) in sorted(buckets.items())]
    # --- per-coin Follow+Hold P/L ---
    coin_agg = {c: [0.0, 0, 0] for c in COINS}
    for r in rows:
        if r["variant"] == "follow_hold" and r.get("pnl") and r["coin"] in coin_agg:
            a = coin_agg[r["coin"]]
            a[0] += float(r["pnl"]); a[1] += 1; a[2] += float(r["pnl"]) > 0
    coin_pnl = [{"coin": c, "pnl": round(v[0], 2), "n": v[1], "wins": v[2]}
                for c, v in coin_agg.items()]
    # --- entry-price buckets, Follow+Hold (edge is not logged per closed
    # trade; entry price is real logged data, no fabricated edge) ---
    entries = entries_map(rows)
    eb = defaultdict(lambda: [0, 0, 0.0])
    for r in rows:
        if r["variant"] == "follow_hold" and r["event"] == "settled":
            p = entries.get((r["variant"], r["ticker"]))
            if p is None:
                continue
            b = eb[int(p * 10) * 10]
            b[0] += 1; b[1] += float(r["pnl"]) > 0; b[2] += float(r["pnl"])
    entry_buckets = [{"bucket": k, "n": n, "wins": w, "pnl": round(s, 2),
                      "avg": round(s / n, 2)}
                     for k, (n, w, s) in sorted(eb.items())]
    # --- race: time-based equity per main crypto lane, anchored to equity ---
    race = {}
    for lane in MAIN_CRYPTO:
        pts, run = [], 100.0
        for r in rows:
            if r["variant"] == lane and r.get("pnl"):
                run += float(r["pnl"])
                pts.append([r["time"], round(run, 2)])
        eq = equities.get(lane)
        if pts and eq is not None:
            shift = round(eq - pts[-1][1], 2)
            pts = [[t, round(v + shift, 2)] for t, v in pts]
        if len(pts) > 140:  # downsample, keep last point exact
            step = len(pts) / 140
            pts = [pts[int(i * step)] for i in range(140)] + [pts[-1]]
        # epoch seconds keeps payload small (proxy truncates big reads)
        race[lane] = [[int(datetime.fromisoformat(t).timestamp()), v]
                      for t, v in pts]
    # --- no-trade gaps >30m in crypto log (downtime + passing; honest label) ---
    times = sorted({r["time"] for r in rows})
    gaps = []
    for a, b in zip(times, times[1:]):
        mins = (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 60
        if mins > 30:
            gaps.append([int(datetime.fromisoformat(a).timestamp()),
                         int(datetime.fromisoformat(b).timestamp()), round(mins)])
    # --- open positions with live bid from ws_prices.json (crypto only) ---
    try:
        with open(os.path.join(HERE, "ws_prices.json")) as f:
            ws = json.load(f)
    except Exception:
        ws = {}
    open_pos = []
    for sec, state in (("crypto", crypto_state), ("sports", sports_state)):
        for lane, v in state.items():
            for p in v.get("positions", []):
                bid = None
                q = ws.get(p.get("ticker", ""))
                if q and p.get("side") in ("yes", "no"):
                    bid = q["yes_bid"] if p["side"] == "yes" else round(1 - q["yes_ask"], 4)
                value = round(p["contracts"] * bid, 2) if bid is not None else None
                open_pos.append({
                    "section": sec, "lane": lane,
                    "coin": p.get("coin", ""), "label": p.get("label", ""),
                    "ticker": p.get("ticker", ""), "side": p.get("side", ""),
                    "entry": p["price"], "contracts": p["contracts"],
                    "cost": p["cost"], "bid": bid, "value": value,
                    "unreal": round(value - p["cost"], 2) if value is not None else None,
                    "prob": p.get("model_p", p.get("fair")), "edge": p.get("edge")})
    # --- stats header ---
    all_lanes = {**crypto_state, **sports_state}
    best = max(equities.items(), key=lambda kv: kv[1]) if equities else (None, 100)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    stats = {
        "total_trades": sum(v.get("trades", 0) for v in all_lanes.values()),
        "best_lane": best[0], "best_equity": best[1],
        "trades_today": sum(1 for r in rows + srows
                            if r["event"] == "enter" and r["time"].startswith(today)),
        "lab_start": times[0] if times else None,
        "calibration_n": matched,
        "open_count": len(open_pos),
        "gap_count": len(gaps),
        "longest_gap_mins": max((g[2] for g in gaps), default=0),
    }
    return {"calibration": calibration, "coin_pnl": coin_pnl,
            "entry_buckets": entry_buckets, "race": race, "gaps": gaps,
            "open_positions": open_pos, "stats": stats}

def snapshot():
    out = {"generated_at": datetime.now(timezone.utc).isoformat(),
           "crypto": {}, "sports": {}, "lane_trades": {}}
    states, all_equities = {}, {}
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
        states[name] = state
        if name == "crypto":
            all_equities.update(equities)
    out["series"] = out["series_crypto"]  # back-compat alias
    try:
        out["insights"] = cached_insights(states.get("crypto", {}),
                                          states.get("sports", {}), all_equities)
    except Exception as e:  # insights must never break standings
        out["insights"] = {"error": str(e)}
    return out

_ins_cache = {"at": 0.0, "data": None}
def cached_insights(crypto_state, sports_state, equities):
    """Heavy insights (calibration/race/gaps over full logs) recompute at
    most every 120s; standings themselves stay 15s-fresh. Open positions
    inside insights may lag up to 120s — lane cards remain realtime."""
    now = time.time()
    if _ins_cache["data"] is None or now - _ins_cache["at"] > 120:
        _ins_cache["data"] = insights(crypto_state, sports_state, equities)
        _ins_cache["at"] = now
    return _ins_cache["data"]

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
    import sys
    sys.path.insert(0, HERE)
    from single_instance import acquire
    acquire("push_standings")
    while True:
        try:
            print("pushed", push(), flush=True)
        except Exception as e:
            print("push error:", e, flush=True)
        time.sleep(15)

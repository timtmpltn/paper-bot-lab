#!/usr/bin/env python3
"""Sports PAPER multi-variant test. No real money/orders/account.
Fair probability = DraftKings moneyline via ESPN scoreboard, vig removed.
Kalshi game-winner markets matched by both team names.
Four variants, $100 fake each, $5 max/trade, max 4 open, 1 per game:
  follow      fair>=55%, ask 50-85c, edge>=5, +20% TP / -40% SL
  longshot    fair<50%,  ask 15-49c, edge>=5, +20% TP / -40% SL
  long_strict fair 35-49%, ask 15-49c, edge>=8, +20% TP / -40% SL
  follow_hold fair>=55%, ask 50-85c, edge>=5, hold to settlement
"""
import csv, json, os, re, sys, time, urllib.request
from datetime import datetime, timezone, timedelta
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from btc15 import fee, get, KALSHI

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "sports_multi_state.json")
LOG = os.path.join(HERE, "sports_multi_log.csv")
MAX_STAKE, MAX_OPEN = 5.00, 4
LEAGUES = [("football", "nfl", "KXNFLGAME"), ("basketball", "nba", "KXNBAGAME"),
           ("hockey", "nhl", "KXNHLGAME"), ("football", "college-football", "KXNCAAFGAME")]
VARIANTS = {
    "follow":      dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.05, tp=1.20, sl=0.60),
    "longshot":    dict(pmin=0.0,  pmax=0.50, amin=0.15, amax=0.49, edge=0.05, tp=1.20, sl=0.60),
    "long_strict": dict(pmin=0.35, pmax=0.50, amin=0.15, amax=0.49, edge=0.08, tp=1.20, sl=0.60),
    "follow_hold": dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.05, tp=None, sl=None),
    # Tim Dec 30: lower bar lane to get sports action, races the 5pt lanes
    "follow_3pt":  dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.03, tp=1.20, sl=0.60),
    "follow_3pt_hold": dict(pmin=0.55, pmax=1.01, amin=0.50, amax=0.85, edge=0.03, tp=None, sl=None),
    # Tim Dec 30: "sports dumb" — bet $5 on ANY 80%+ favorite, no edge check.
    # Control group for the favorite-longshot question. Holds to settlement.
    "dumb_80": dict(pmin=0.80, pmax=1.01, amin=0.50, amax=0.95, edge=-1.0, tp=None, sl=None, floor_value=2.50),
    # Dumb-but-not-stupid: 75-88% favorites, only if price within 2pts of fair,
    # same $2.50 value floor. The favorite-longshot sweet spot per research.
    "dumb_smart": dict(pmin=0.75, pmax=0.88, amin=0.50, amax=0.92, edge=-0.02, tp=None, sl=None, floor_value=2.50),
    # Tim Dec 30: narrower band 72-83% (new lane, original keeps racing)
    "dumb_72_83": dict(pmin=0.72, pmax=0.83, amin=0.50, amax=0.90, edge=-0.02, tp=None, sl=None, floor_value=2.50),
    # Tim Dec 30: "dumb dumb combo" — parlay of 80%+ favorites, simulated.
    # Price = product of asks; pays $1/contract only if ALL legs win.
    "dumb_combo": dict(pmin=0.80, pmax=1.01, amin=0.50, amax=0.95, edge=-1.0, tp=None, sl=None, combo=True),
    # Tim Dec 30: Kalshi sits ~2.x pts over fair, so 3pt tolerance lane
    "dumb_72_83_3pt": dict(pmin=0.72, pmax=0.83, amin=0.50, amax=0.90, edge=-0.03, tp=None, sl=None, floor_value=2.50),
}


def espn(sport, league):
    req = urllib.request.Request(
        f"https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/scoreboard",
        headers={"User-Agent": "Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req, timeout=20))


def implied(ml):
    ml = int(ml)
    return abs(ml) / (abs(ml) + 100) if ml < 0 else 100 / (ml + 100)


def norm(s):
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def fair_probs():
    """Return list of games: {teams: {norm_name: fair_p}, label, start}"""
    games = []
    for sport, league, series in LEAGUES:
        try:
            data = espn(sport, league)
        except Exception as e:
            print(f"espn {league} error {e}", flush=True)
            continue
        for e in data.get("events", []):
            comp = e["competitions"][0]
            odds = comp.get("odds") or []
            if not odds or not odds[0].get("moneyline"):
                continue
            ml = odds[0]["moneyline"]
            try:
                home_ml = ml["home"]["close"]["odds"]
                away_ml = ml["away"]["close"]["odds"]
            except Exception:
                continue
            ph, pa = implied(home_ml), implied(away_ml)
            total = ph + pa
            teams = {}
            for c in comp["competitors"]:
                p = (ph if c["homeAway"] == "home" else pa) / total
                teams[norm(c["team"]["displayName"])] = p
                teams[norm(c["team"].get("location", ""))] = p
                teams[norm(c["team"].get("name", ""))] = p
            games.append({"teams": teams, "label": e["name"], "start": e["date"],
                          "league": league, "series": series})
    return games


def kalshi_games():
    out = []
    for _sport, _league, series in LEAGUES:
        try:
            from kalshi_auth import signed_get
            data = signed_get(f"/trade-api/v2/markets?series_ticker={series}&status=open&limit=100")
        except Exception as e:
            print(f"kalshi {series} error {e}", flush=True)
            continue
        by_event = {}
        for m in data.get("markets", []):
            by_event.setdefault(m["event_ticker"], []).append(m)
        for ev, ms in by_event.items():
            if len(ms) == 2:
                out.append((ev, ms, series))
        time.sleep(1)
    return out


def load():
    if os.path.exists(STATE):
        state = json.load(open(STATE))
        for k in VARIANTS:
            state.setdefault(k, {"bankroll": 100.0, "positions": [], "trades": 0,
                                 "wins": 0, "pnl": 0.0, "entered": []})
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


def step(state):
    now = datetime.now(timezone.utc).isoformat()
    games = fair_probs()
    # 1) manage open positions: settle / TP / SL
    for name, cfg in VARIANTS.items():
        st = state[name]
        still = []
        for pos in st["positions"]:
            if pos["ticker"].startswith("COMBO"):
                results = []
                for leg in pos.get("legs", []):
                    try:
                        from kalshi_auth import signed_get
                        results.append((signed_get(f"/trade-api/v2/markets/{leg}")["market"].get("result") or "").lower())
                    except Exception:
                        results.append("")
                    time.sleep(0.5)
                if any(r == "no" for r in results):
                    credit, event = 0.0, "settled"
                elif results and all(r == "yes" for r in results):
                    credit, event = float(pos["contracts"]), "settled"
                else:
                    still.append(pos); continue
                pnl = round(credit - pos["cost"], 2)
                st.update(bankroll=round(st["bankroll"] + credit, 2),
                          trades=st["trades"] + 1,
                          wins=st["wins"] + (1 if pnl > 0 else 0),
                          pnl=round(st["pnl"] + pnl, 2))
                log({"time": now, "variant": name, "event": event,
                     "ticker": pos["ticker"], "label": pos["label"],
                     "price": 1.0 if credit else 0.0, "pnl": pnl,
                     "bankroll": st["bankroll"]})
                continue
            try:
                from kalshi_auth import signed_get
                m = signed_get(f"/trade-api/v2/markets/{pos['ticker']}")["market"]
            except Exception:
                still.append(pos)
                continue
            result = (m.get("result") or "").lower()
            bid = float(m.get("yes_bid_dollars") or 0)
            credit = event = None
            if result in ("yes", "no"):
                credit, event = (pos["contracts"] if result == "yes" else 0.0), "settled"
            elif cfg.get("floor_value") and bid > 0 and bid * pos["contracts"] < cfg["floor_value"]:
                credit, event = round(pos["contracts"] * (bid - fee(bid)), 2), "cash_out"
            elif cfg["tp"] and bid > 0 and (bid >= pos["price"] * cfg["tp"] or bid <= pos["price"] * cfg["sl"]):
                credit, event = round(pos["contracts"] * (bid - fee(bid)), 2), "cash_out"
            if event:
                pnl = round(credit - pos["cost"], 2)
                st.update(bankroll=round(st["bankroll"] + credit, 2),
                          trades=st["trades"] + 1,
                          wins=st["wins"] + (1 if pnl > 0 else 0),
                          pnl=round(st["pnl"] + pnl, 2))
                log({"time": now, "variant": name, "event": event,
                     "ticker": pos["ticker"], "label": pos["label"],
                     "price": bid, "pnl": pnl, "bankroll": st["bankroll"]})
            else:
                still.append(pos)
            time.sleep(0.5)
        st["positions"] = still
    # 2) entries
    matched = 0
    combo_candidates = []
    for ev, ms, series in kalshi_games():
        subs = [norm(m.get("yes_sub_title") or "") for m in ms]
        # ticker embeds game date like 27JAN03; ESPN start must be within a day
        import re as _re
        dm = _re.search(r"-(\d{2}[A-Z]{3}\d{2})", ev)
        tdate = None
        if dm:
            try:
                tdate = datetime.strptime(dm.group(1), "%y%b%d").replace(tzinfo=timezone.utc)
            except Exception:
                tdate = None
        game = None
        for g in games:
            if tdate:
                try:
                    gdate = datetime.fromisoformat(g["start"].replace("Z", "+00:00"))
                except Exception:
                    continue
                if abs((gdate - tdate).days) > 1:
                    continue
            if g["series"] == series and all(any(s and (s in t or t in s) for t in g["teams"]) for s in subs):
                game = g
                break
        if not game:
            continue
        matched += 1
        for m, sub in zip(ms, subs):
            fair = next((p for t, p in game["teams"].items()
                         if sub and (sub in t or t in sub)), None)
            ask = float(m.get("yes_ask_dollars") or 0)
            if fair is None or ask <= 0:
                continue
            edge = fair - (ask + fee(ask))
            if fair >= 0.80 and ask <= 0.95:
                combo_candidates.append((m["ticker"], m.get("yes_sub_title"), ask, fair))
            for name, cfg in VARIANTS.items():
                if cfg.get("combo"):
                    continue
                st = state[name]
                if (ev in st["entered"] or len(st["positions"]) >= MAX_OPEN
                        or st["bankroll"] < MAX_STAKE):
                    continue
                if (cfg["pmin"] <= fair < cfg["pmax"]
                        and cfg["amin"] <= ask <= cfg["amax"]
                        and edge >= cfg["edge"]):
                    contracts = int(MAX_STAKE // (ask + fee(ask)))
                    if contracts < 1:
                        continue
                    cost = round(contracts * (ask + fee(ask)), 2)
                    st["bankroll"] = round(st["bankroll"] - cost, 2)
                    st["entered"].append(ev)
                    st["positions"].append(
                        {"ticker": m["ticker"], "label": f"{m.get('yes_sub_title')} ({game['label']})",
                         "price": ask, "contracts": contracts, "cost": cost,
                         "fair": round(fair, 3), "edge": round(edge, 3)})
                    log({"time": now, "variant": name, "event": "enter",
                         "ticker": m["ticker"],
                         "label": f"{m.get('yes_sub_title')} ({game['label']})",
                         "price": ask, "pnl": "", "bankroll": st["bankroll"]})
    # dumb dumb combo: one parlay per day from today's 80%+ favorites (max 4 legs)
    st = state.get("dumb_combo")
    today = now[:10]
    if st is not None and len(combo_candidates) >= 3 and today not in st["entered"] \
            and len(st["positions"]) < MAX_OPEN and st["bankroll"] >= MAX_STAKE:
        legs = combo_candidates[:4]
        price = 1.0
        for _, _, ask, _ in legs:
            price *= ask
        contracts = int(MAX_STAKE // (price + fee(price)))
        if contracts >= 1:
            cost = round(contracts * (price + fee(price)), 2)
            st["bankroll"] = round(st["bankroll"] - cost, 2)
            st["entered"].append(today)
            label = " + ".join(str(x[1]) for x in legs)
            st["positions"].append({"ticker": f"COMBO-{today}", "label": label,
                "price": round(price, 3), "contracts": contracts, "cost": cost,
                "legs": [x[0] for x in legs],
                "fair": round(__import__("math").prod(x[3] for x in legs), 3), "edge": 0})
            log({"time": now, "variant": "dumb_combo", "event": "enter",
                 "ticker": f"COMBO-{today}", "label": label,
                 "price": round(price, 3), "pnl": "", "bankroll": st["bankroll"]})
    print(f"scan done: {len(games)} espn games w/ odds, {matched} matched kalshi games", flush=True)
    save(state)


if __name__ == "__main__":
    minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 0
    if minutes > 0:  # lock BEFORE load/save: a duplicate must not touch state
        from single_instance import acquire
        acquire("sports_multi")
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
            time.sleep(900)
        for k, v in state.items():
            print(f"DONE {k} bankroll=${v['bankroll']} trades={v['trades']} "
                  f"wins={v['wins']} pnl={v['pnl']} open={len(v['positions'])}", flush=True)

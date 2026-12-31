#!/usr/bin/env python3
"""Generate sexy standalone dashboard.html from bot state/logs."""
import csv, json, os
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "dashboard.html")

def load(f):
    p = os.path.join(HERE, f)
    return json.load(open(p)) if os.path.exists(p) else {}

def rows(f):
    p = os.path.join(HERE, f)
    return list(csv.DictReader(open(p))) if os.path.exists(p) else []

crypto, sports = load("crypto_multi_state.json"), load("sports_multi_state.json")
clog, slog, cal = rows("crypto_multi_log.csv"), rows("sports_multi_log.csv"), rows("crypto_calibration.csv")

LANES = {
 "follow": ("Follow", "55%+ only · +20% / -40% exits", "#22d3ee"),
 "longshot": ("Longshot", "Under 50% · 7pt edge", "#f472b6"),
 "long_strict": ("Longshot Strict", "35-49% · 12pt edge", "#a78bfa"),
 "follow_hold": ("Follow + Hold", "55%+ · ride to settlement", "#34d399"),
 "momentum_exit": ("Momentum Exit", "55%+ · sell the spike", "#fbbf24"),
 "quick_exit": ("Quick Exit", "55%+ · cash out at +10%", "#38bdf8"),
 "momentum_quick": ("Momentum Quick", "55%+ · sell spike or +10%", "#a78bfa"),
 "momentum_smart": ("Momentum Smart", "55%+ · sell at fair value", "#f472b6"),
 "trend_rider": ("Trend Rider", "Follow + trend filter only", "#38bdf8"),
 "trend_rider_loose": ("Trend Rider Loose", "Follow + loose trend filter", "#7dd3fc"),
 "hold_92": ("Hold 92", "no stop-loss · sell only at 92c", "#facc15"),
 "follow_3pt": ("Follow 3pt", "55%+ · 3pt edge · +20%/-40%", "#38bdf8"),
 "follow_3pt_hold": ("Follow 3pt Hold", "55%+ · 3pt edge · hold", "#4ade80"),
 "dumb_80": ("Dumb 80", "any 80%+ favorite · $5 · $2.50 floor", "#fb923c"),
 "dumb_smart": ("Dumb Smart", "75-88% fav · fair price · $2.50 floor", "#facc15"),
 "dumb_72_83": ("Dumb 72-83", "72-83% fav · fair price · $2.50 floor", "#4ade80"),
 "dumb_combo": ("Dumb Dumb Combo", "parlay of 80%+ favorites", "#e879f9"),
 "dumb_72_83_3pt": ("Dumb 72-83 (3pt)", "72-83% fav · within 3pts of fair", "#2dd4bf"),
}

DETAILS = {
 "follow": "Only bets when the math says 55% or better AND the price is at least 7 points cheaper than fair. Sells at +20% profit or cuts at -40% loss. The disciplined baseline every other lane is judged against.",
 "longshot": "Bets the underdog side (under 50%) when it looks 7+ points too cheap. Tim's suspect: cheap longshots usually lose more than they win. Kept as the control group to prove it.",
 "long_strict": "Longshots, but only 35-49% and only when the math shows a big 12+ point edge. Tests whether strict math can rescue underdog betting.",
 "follow_hold": "Same picks as Follow, but never sells early — rides every bet to the final whistle. Tests whether cashing out helps or hurts.",
 "momentum_exit": "Same picks as Follow, but sells when the price spikes past what the math says it's worth — harvesting other people's overreaction. Weakness: sometimes watches a win dip back into a loss.",
 "quick_exit": "Tim's idea: same picks, cash out fast at +10% before the dip comes. More small wins, but fees eat a bigger share of each.",
 "momentum_quick": "Tim's combo: sell the spike OR take +10%, whichever comes first. Built after watching wins dip back into losses.",
 "momentum_smart": "The grown-up Momentum Quick: sells when price reaches fair value (not a fixed +10%), sells spikes instantly, and once up 10% never gives back below +5%. Buy the mispricing, sell when it's corrected.",
 "trend_rider": "Tim's regime idea: identical to Follow, but only trades when the last hour actually trended (price traveled in a straight-ish line, not a scribble). Sits out whipsaw chop and keeps its money.",
 "trend_rider_loose": "Same regime idea, looser bar: the strict version sat out everything because real trend scores run 0.22-0.39. This one trades unless the last hour was pure scribble.",
 "hold_92": "Tim Dec 31: Follow entries, no stop-loss, cash out only if the bid hits 92c. Tests whether late insurance is worth giving up 8c of upside vs Follow+Hold.",
 "follow_3pt": "Sports version of Follow with a lower bar: bets when Kalshi is just 3 points cheaper than the sportsbook. Tests if the 5-point bar was too strict.",
 "follow_3pt_hold": "Same 3-point sports picks, held to the final whistle instead of cashing out.",
 "dumb_80": "Tim's control group: bets $5 on ANY team the sportsbook calls 80%+ likely, no edge check at all. Cashes out if the position value falls below $2.50 (Tim's loss rule). Tests whether just betting big favorites makes money.",
 "dumb_smart": "Dumb-but-not-stupid: 75-88% favorites only, and only when Kalshi's price is within 2 points of fair — no overpaying. Same $2.50 value floor. Research says this band is where favorites are priced fairest.",
 "dumb_72_83": "Tim's narrower band: 72-83% favorites, price within 2 points of fair, $2.50 value floor. Avoids the 85%+ zone where one upset erases many wins, and the coin-flip zone below 72%.",
 "dumb_combo": "Tim's parlay: bundles 3-4 big favorites into ONE ticket. All must win or it pays zero. Feels like free money; math says each leg's overpay multiplies. Simulated at product-of-prices.",
 "dumb_72_83_3pt": "Tim noticed Kalshi prices favorites ~2.x points over fair, so this lane allows up to 3 points over — trades a little overpay for actually getting bets down. Races the strict 2-point version.",
}

def mini_spark(log, lane, color, w=320, h=56):
    pts, cum = [100.0], 100.0
    for r in log:
        if r["variant"] == lane and r.get("pnl"):
            cum += float(r["pnl"]); pts.append(round(cum, 2))
    if len(pts) < 2: pts = pts + pts
    lo, hi = min(pts + [100]), max(pts + [100]); rng = (hi - lo) or 1
    step = w / (len(pts) - 1)
    xy = " ".join(f"{i*step:.1f},{h-5-(p-lo)/rng*(h-10):.1f}" for i, p in enumerate(pts))
    y100 = h - 5 - (100 - lo) / rng * (h - 10)
    area = f"0,{h} " + xy + f" {w},{h}"
    return (f'<svg class="mini" viewBox="0 0 {w} {h}" preserveAspectRatio="none">'
            f'<polygon points="{area}" fill="{color}" opacity="0.14"/>'
            f'<line x1="0" y1="{y100:.1f}" x2="{w}" y2="{y100:.1f}" stroke="#475569" stroke-dasharray="4 4"/>'
            f'<polyline points="{xy}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round"/></svg>')

def lane_cards(state, log=()):
    cards = ""
    for k, (name, desc, color) in LANES.items():
        v = state.get(k)
        if not v: continue
        equity = v["bankroll"] + sum(p["cost"] for p in v["positions"])
        pnl = equity - 100
        cls = "pos" if pnl >= 0 else "neg"
        wr = f"{v['wins']}/{v['trades']}" if v["trades"] else "—"
        cards += f"""<div class="card lane-card" style="--c:{color}" onclick="this.classList.toggle('expanded')">
          <div class="lane">{name} <span class="chev">▾</span></div><div class="desc">{desc}</div>
          <div class="bigrow"><div class="big {cls}">${equity:,.2f}</div>
          <div class="miniwrap">{mini_spark(log, k, color, w=180, h=44)}</div></div>
          <div class="meta"><span class="{cls}">{pnl:+.2f}</span> · wins {wr} · open {len(v['positions'])}</div>
          <div class="bar"><div style="width:{max(0,min(100,equity))}%;background:{color}"></div></div>
          <div class="detail"><p>{DETAILS.get(k,'')}</p>
          <p class="stats">Started $100 fake · max $5/trade · {v['trades']} trades · {v['wins']} wins · {len(v['positions'])} open now</p></div>
        </div>"""
    return cards

def trade_rows(log, limit=25):
    entries = {}
    for r in log:
        if r["event"] == "enter":
            entries[(r["variant"], r["ticker"])] = float(r["price"])
    out = ""
    for r in reversed(log[-limit:]):
        pnl = r.get("pnl") or ""
        cls = "pos" if pnl and float(pnl) > 0 else ("neg" if pnl else "")
        pnl_s = f"{float(pnl):+.2f}" if pnl else "—"
        price = float(r["price"]) * 100
        if r["event"] == "enter":
            move = f"bought {price:.0f}¢"
        elif r["event"] == "settled":
            e = entries.get((r["variant"], r["ticker"]))
            move = (f"{e*100:.0f}¢ → settled {price:.0f}¢" if e is not None
                    else f"settled {price:.0f}¢")
        else:
            e = entries.get((r["variant"], r["ticker"]))
            move = (f"{e*100:.0f}¢ → sold {price:.0f}¢" if e is not None
                    else f"sold {price:.0f}¢")
        out += (f"<tr><td>{r['time'][11:19]}</td><td>{r['variant']}</td>"
                f"<td>{r.get('coin','')}</td><td>{r['event']}</td>"
                f"<td>{r.get('side','')}</td><td><b>{move}</b></td>"
                f"<td class='{cls}'>{pnl_s}</td></tr>")
    return out or "<tr><td colspan=7>No trades yet — passing is free.</td></tr>"

html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Paper Bot Lab — Tim</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;font-family:Inter,system-ui,sans-serif;color:#e5e7eb;
background:radial-gradient(1000px 500px at 20% -10%,#164e63,transparent),radial-gradient(900px 500px at 90% 0,#4a044e,transparent),#070b14;min-height:100vh;padding:32px}}
h1{{font-size:42px;margin:0;letter-spacing:-1px}}h1 span{{background:linear-gradient(90deg,#22d3ee,#a78bfa,#f472b6);-webkit-background-clip:text;color:transparent}}
.sub{{color:#94a3b8;margin:6px 0 28px}}h2{{margin:34px 0 14px;font-size:20px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px}}
.card{{background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);border-top:3px solid var(--c);
border-radius:16px;padding:18px;backdrop-filter:blur(8px);box-shadow:0 12px 40px rgba(0,0,0,.35)}}
.lane{{font-weight:800;font-size:17px}}.desc{{color:#94a3b8;font-size:12px;margin:2px 0 12px}}
.big{{font-size:34px;font-weight:900}}.meta{{color:#cbd5e1;font-size:13px;margin:4px 0 12px}}
.pos{{color:#34d399}}.neg{{color:#fb7185}}
.bar{{height:6px;background:rgba(255,255,255,.08);border-radius:99px;overflow:hidden}}
.bar div{{height:100%;border-radius:99px}}
table{{width:100%;border-collapse:collapse;background:rgba(255,255,255,.04);border-radius:14px;overflow:hidden}}
th,td{{padding:10px 12px;text-align:left;font-size:13px;border-bottom:1px solid rgba(255,255,255,.06)}}
th{{color:#94a3b8;text-transform:uppercase;font-size:11px;letter-spacing:.08em}}
.note{{color:#94a3b8;font-size:13px;line-height:1.6;max-width:760px}}
.lane-card{{cursor:pointer;transition:all .45s cubic-bezier(.22,1,.36,1)}}
.lane-card:hover{{transform:translateY(-3px);border-color:var(--c)}}
.lane-card.expanded{{grid-column:span 2;transform:scale(1.02);border-color:var(--c);
box-shadow:0 20px 60px rgba(0,0,0,.5),0 0 0 1px var(--c),0 0 40px -8px var(--c)}}
.chev{{float:right;color:#94a3b8;transition:transform .4s;font-size:14px}}
.lane-card.expanded .chev{{transform:rotate(180deg)}}
.detail{{max-height:0;opacity:0;overflow:hidden;transition:max-height .5s ease,opacity .4s ease,margin .4s}}
.lane-card.expanded .detail{{max-height:340px;opacity:1;margin-top:14px}}
.detail p{{color:#cbd5e1;font-size:14px;line-height:1.65;margin:0 0 8px}}
.bigrow{{display:flex;align-items:center;gap:14px}}
.miniwrap{{flex:1;min-width:0}}
.mini{{width:100%;height:44px;display:block;margin:6px 0 10px;border-radius:10px;background:rgba(255,255,255,.03)}}
.detail .stats{{color:#94a3b8;font-size:12px;text-transform:uppercase;letter-spacing:.06em}}
@media(max-width:640px){{.lane-card.expanded{{grid-column:span 1}}}}
.pill{{display:inline-block;padding:4px 10px;border:1px solid rgba(255,255,255,.15);border-radius:99px;font-size:12px;color:#cbd5e1;margin-right:6px}}
</style></head><body>
<h1>Paper Bot <span>Lab</span></h1>
<div class="sub">Fake money. Real math. Updated {datetime.now():%b %d, %Y %I:%M %p} CT · Calibration snapshots: {len(cal)}</div>
<span class="pill">5 coins · BTC ETH SOL XRP DOGE</span><span class="pill">Sports: NFL NBA NHL NCAAF</span><span class="pill">$5 max / trade</span>
<h2>Crypto lanes</h2><div class="grid">{lane_cards(crypto, clog)}</div>
<h2>Sports lanes</h2><div class="grid">{lane_cards(sports, slog)}</div>
<h2>Recent crypto trades</h2>
<table><tr><th>Time UTC</th><th>Lane</th><th>Coin</th><th>Event</th><th>Side</th><th>Bought → Sold</th><th>P/L</th></tr>{trade_rows(clog)}</table>
<h2>Recent sports trades</h2>
<table><tr><th>Time UTC</th><th>Lane</th><th></th><th>Event</th><th></th><th>Bought → Sold</th><th>P/L</th></tr>{trade_rows(slog)}</table>
<h2>Lab rules</h2>
<p class="note">Never tweak a running lane — spawn a new lane and race it. Judge by calibration and closing-line value, not luck.
Sub-50% bets only with strict math. Passing is free. Paper proof (hundreds of trades) before any real money.</p>
</body></html>"""

open(OUT, "w").write(html)
print(OUT)

# ---- v2 enrichment: charts + expandable lane details + calibration ----
# (regenerates dashboard.html with extra sections injected before </body>)
def equity_series(log, lane):
    pts, cum = [100.0], 100.0
    for r in log:
        if r["variant"] == lane and r.get("pnl"):
            cum += float(r["pnl"]); pts.append(round(cum, 2))
    return pts

def spark(pts, color, w=560, h=120):
    if len(pts) < 2: pts = pts + pts
    lo, hi = min(pts + [100]), max(pts + [100])
    rng = (hi - lo) or 1
    step = w / (len(pts) - 1)
    xy = " ".join(f"{i*step:.1f},{h-8-(p-lo)/rng*(h-16):.1f}" for i, p in enumerate(pts))
    y100 = h - 8 - (100 - lo) / rng * (h - 16)
    return (f'<svg viewBox="0 0 {w} {h}" style="width:100%;height:auto">'
            f'<line x1="0" y1="{y100:.1f}" x2="{w}" y2="{y100:.1f}" stroke="#475569" stroke-dasharray="4 4"/>'
            f'<polyline points="{xy}" fill="none" stroke="{color}" stroke-width="3" stroke-linejoin="round"/></svg>')

_bid_cache = {}
def live_bid(ticker, side):
    if ticker not in _bid_cache:
        try:
            import urllib.request
            req = urllib.request.Request(
                f"https://external-api-read.kalshi.com/trade-api/v2/markets/{ticker}",
                headers={"User-Agent": "paper-bot-lab"})
            m = json.load(urllib.request.urlopen(req, timeout=8))["market"]
            _bid_cache[ticker] = {"yes": float(m["yes_bid_dollars"]),
                                  "no": float(m["no_bid_dollars"]),
                                  "status": m.get("status"), "result": m.get("result")}
        except Exception:
            _bid_cache[ticker] = None
    return _bid_cache[ticker]

def lane_details(state, log, title):
    out = f"<h2>{title} — click a lane to open details</h2>"
    for k, (name, desc, color) in LANES.items():
        v = state.get(k)
        if not v: continue
        equity = v["bankroll"] + sum(p["cost"] for p in v["positions"])
        def pos_row(p):
            info = live_bid(p["ticker"], p.get("side", "yes"))
            side = p.get("side", "yes")
            if info and info.get("result") in ("yes", "no"):
                won = info["result"] == side
                v_now = p["contracts"] * 1.0 if won else 0.0
                u = v_now - p["cost"]; cls = "pos" if u >= 0 else "neg"
                now = "settled " + ("100¢ ✓" if won else "0¢ ✗")
                val = f"${v_now:.2f}"; unrl = f"<span class='{cls}'>{u:+.2f}</span>"
            elif info and info.get("status") in ("closed", "finalized", "determined"):
                now, val, unrl = "settling…", "pending", "—"
            elif info is None:
                now, val, unrl = "—", "—", "—"
            else:
                bid = info[side]
                v_now = bid * p["contracts"]; u = v_now - p["cost"]
                cls = "pos" if u >= 0 else "neg"
                now = f"{bid*100:.1f}¢"; val = f"${v_now:.2f}"
                unrl = f"<span class='{cls}'>{u:+.2f}</span>"
            return (f"<tr><td>{p.get('coin','')}</td><td>{p.get('label', p['ticker'])}</td>"
                    f"<td>{p.get('side','yes')}</td><td>{p['price']*100:.0f}¢</td>"
                    f"<td><b>{now}</b></td><td>{p['contracts']}</td><td>${p['cost']:.2f}</td>"
                    f"<td><b>{val}</b></td><td>{unrl}</td>"
                    f"<td>{p.get('model_p', p.get('fair',''))}</td><td>{p.get('edge','')}</td></tr>")
        pos_rows = "".join(pos_row(p) for p in v["positions"]) or \
            "<tr><td colspan=11>No open positions</td></tr>"
        lane_log = [r for r in log if r["variant"] == k]
        out += f"""<details class="card" style="--c:{color};margin-bottom:12px">
        <summary style="cursor:pointer;font-weight:800;font-size:17px">{name}
        <span style="float:right">${equity:,.2f} · {v['wins']}/{v['trades']} wins · {len(v['positions'])} open</span></summary>
        <p class="desc">{desc}</p>{spark(equity_series(log, k), color)}
        <h3>Open positions</h3>
        <table><tr><th>Coin</th><th>Market</th><th>Side</th><th>Entry</th><th>Now (bid)</th><th>Contracts</th><th>Cost</th><th>Value now</th><th>Unrealized</th><th>Model p</th><th>Edge</th></tr>{pos_rows}</table>
        <h3>Trade history</h3>
        <table><tr><th>Time UTC</th><th>Lane</th><th>Coin</th><th>Event</th><th>Side</th><th>Bought → Sold</th><th>P/L</th></tr>{trade_rows(lane_log, 50)}</table>
        </details>"""
    return out

def calibration_chart():
    if not cal: return ""
    pts = ""
    for r in cal:
        x = float(r["yes_ask"]) * 560; y = 280 - float(r["model_p_yes"]) * 280
        pts += f'<circle cx="{x:.0f}" cy="{y:.0f}" r="5" fill="#22d3ee" opacity=".75"><title>{r["coin"]} model {r["model_p_yes"]} ask {r["yes_ask"]}</title></circle>'
    return f"""<h2>Calibration — model vs market ({len(cal)} snapshots)</h2>
    <p class="note">Each dot: Kalshi ask (→) vs our model's probability (↑). Dots above the diagonal = model thinks it's underpriced. Hover for details.</p>
    <svg viewBox="0 0 560 280" style="width:100%;max-width:760px;background:rgba(255,255,255,.04);border-radius:14px">
    <line x1="0" y1="280" x2="560" y2="0" stroke="#475569" stroke-dasharray="4 4"/>{pts}</svg>"""

extra = lane_details(crypto, clog, "Crypto") + lane_details(sports, slog, "Sports") + calibration_chart()
extra += """<script>
const q=document.createElement('input');q.placeholder='Search trades, coins, lanes…';
q.style.cssText='width:100%;padding:12px 16px;border-radius:12px;border:1px solid rgba(255,255,255,.15);background:rgba(255,255,255,.06);color:#e5e7eb;margin:10px 0';
document.querySelector('h1').after(q);
q.addEventListener('input',()=>{const s=q.value.trim().toLowerCase();
document.querySelectorAll('table tr').forEach(tr=>{
 if(tr.querySelector('th'))return;
 const hit=!s||tr.textContent.toLowerCase().includes(s);
 tr.style.display=hit?'':'none';
 tr.style.background=(s&&hit)?'rgba(34,211,238,.18)':'';
 if(s&&hit){const d=tr.closest('details');if(d)d.open=true;}});});
</script>"""
html2 = open(OUT).read().replace("</body>", extra + "</body>")
open(OUT, "w").write(html2)
print("v2 injected", len(html2))

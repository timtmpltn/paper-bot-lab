#!/usr/bin/env python3
"""Kalshi WebSocket ticker feed -> ws_prices.json (atomic writes).

Subscribes to ticker channel for current+next 15m crypto markets,
resubscribes each window. Read-only key signs the handshake.
Bots read the JSON cache; polling remains fallback if stale.
"""
import base64, json, os, sys, time
sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.12/site-packages"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import websocket
from kalshi_auth import KEY_ID, _load_key, signed_get

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "ws_prices.json")
WS_URL = "wss://api.elections.kalshi.com/trade-api/ws/v2"
SERIES = ["KXBTC15M", "KXETH15M", "KXSOL15M", "KXXRP15M", "KXDOGE15M"]

def current_tickers():
    tickers = []
    for s in SERIES:
        d = signed_get(f"/trade-api/v2/markets?series_ticker={s}&status=open&limit=4")
        ms = sorted(d.get("markets", []), key=lambda m: m["close_time"])
        tickers += [m["ticker"] for m in ms[:2]]
    return tickers

def auth_headers():
    ts = str(int(time.time() * 1000))
    msg = (ts + "GET" + "/trade-api/ws/v2").encode()
    sig = base64.b64encode(_load_key().sign(msg)).decode()
    return [f"KALSHI-ACCESS-KEY: {KEY_ID}",
            f"KALSHI-ACCESS-SIGNATURE: {sig}",
            f"KALSHI-ACCESS-TIMESTAMP: {ts}"]

def run():
    prices, subscribed = {}, []
    last_sub, last_write = 0, 0
    while True:
        try:
            ws = websocket.create_connection(WS_URL, header=auth_headers(), timeout=30)
            print("ws connected", flush=True)
            cmd_id = 1
            while True:
                now = time.time()
                if now - last_sub > 240:  # refresh tickers every 4 min
                    tickers = current_tickers()
                    if tickers != subscribed:
                        ws.send(json.dumps({"id": cmd_id, "cmd": "subscribe",
                            "params": {"channels": ["ticker"],
                                       "market_tickers": tickers}}))
                        cmd_id += 1
                        subscribed = tickers
                        print("subscribed", tickers, flush=True)
                    last_sub = now
                ws.settimeout(5)
                try:
                    raw = ws.recv()
                except websocket.WebSocketTimeoutException:
                    continue
                msg = json.loads(raw)
                if msg.get("type") == "ticker":
                    m = msg["msg"]
                    prices[m["market_ticker"]] = {
                        "yes_bid": float(m.get("yes_bid_dollars") or 0),
                        "yes_ask": float(m.get("yes_ask_dollars") or 0),
                        "ts": time.time()}
                    if now - last_write > 1:
                        tmp = OUT + ".tmp"
                        json.dump(prices, open(tmp, "w"))
                        os.replace(tmp, OUT)
                        last_write = now
        except Exception as e:
            print("ws error, reconnect in 10s:", e, flush=True)
            time.sleep(10)

if __name__ == "__main__":
    from single_instance import acquire
    acquire("ws_feed")
    run()

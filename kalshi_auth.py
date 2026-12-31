"""Kalshi authenticated read-only requests (Ed25519 signing).

Key: read-only scope, created Dec 31 2026. Private key lives at
~/.kalshi/private_key.pem (600 perms), never in the repo.
Signing: base64(Ed25519_sign(timestamp_ms + METHOD + path)).
"""
import base64, json, os, sys, time, urllib.request

sys.path.insert(0, os.path.expanduser("~/.local/lib/python3.12/site-packages"))
from cryptography.hazmat.primitives import serialization

KEY_ID = "6acfe226-3cd4-4ee8-befb-1c8f7d0e5f4d"
BASE = "https://api.elections.kalshi.com"
_key = None

def _load_key():
    global _key
    if _key is None:
        with open(os.path.expanduser("~/.kalshi/private_key.pem"), "rb") as f:
            _key = serialization.load_pem_private_key(f.read(), password=None)
    return _key

def signed_get(path):
    """GET an authenticated Kalshi path, e.g. /trade-api/v2/markets?..."""
    ts = str(int(time.time() * 1000))
    msg = (ts + "GET" + path.split("?")[0]).encode()
    sig = base64.b64encode(_load_key().sign(msg)).decode()
    req = urllib.request.Request(BASE + path, headers={
        "KALSHI-ACCESS-KEY": KEY_ID,
        "KALSHI-ACCESS-SIGNATURE": sig,
        "KALSHI-ACCESS-TIMESTAMP": ts,
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

if __name__ == "__main__":
    data = signed_get("/trade-api/v2/exchange/status")
    print("auth ok:", data)

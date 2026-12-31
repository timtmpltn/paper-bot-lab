#!/usr/bin/env python3
"""Regenerate dashboard and deploy to Vercel production."""
import base64, gzip, json, subprocess, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
subprocess.run(["python3", os.path.join(HERE, "make_dashboard.py")], check=True)
html = open(os.path.join(HERE, "dashboard.html")).read()
# auto-reload in browser every 20s so open page stays fresh
html = html.replace("</body>", "<script>setTimeout(()=>location.reload(),20000)</script></body>")
# The dashboard outgrew the OS single-argument limit (~128KB) for
# --arguments-json, so ship it gzip+base64 inside a small loader page
# that decompresses and renders the exact same HTML in the browser.
payload = base64.b64encode(gzip.compress(html.encode("utf-8"), 9)).decode("ascii")
loader = (
    "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
    "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
    "<title>Paper Bot Lab — Tim</title></head><body>"
    "<script>const b=\"" + payload + "\";"
    "(async()=>{const bin=Uint8Array.from(atob(b),c=>c.charCodeAt(0));"
    "const text=await new Response(new Blob([bin]).stream()"
    ".pipeThrough(new DecompressionStream('gzip'))).text();"
    "document.open();document.write(text);document.close();})();</script>"
    "</body></html>"
)
args = {"teamId": "team_8aTFLbnyEzqjXq1A96Xfn0IH", "requestBody": {
    "name": "paper-bot-lab", "target": "production",
    "projectSettings": {"framework": None},
    "files": [{"file": "index.html", "data": loader, "encoding": "utf-8"}]}}
r = subprocess.run(["/opt/hatch/bin/vercel", "call-tool", "--name", "create_deployment",
                    "--arguments-json", json.dumps(args)], capture_output=True, text=True)
print(r.stdout[-500:], r.stderr[-300:])
if r.returncode != 0 or "402" in r.stdout or "error" in r.stdout.lower()[:200]:
    print("DEPLOY FAILED (likely Vercel daily limit)", file=sys.stderr)
    sys.exit(1)

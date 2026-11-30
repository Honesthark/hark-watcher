# BTW range watch (user "yes" 2026-11-30 09:16 WAT, after the Nox Flow post: BTW tagged the liq band and turned). BTW 1.6553 at 09:15 WAT, 24h high 1.7202, lower highs since 03:00. MEXC ask walls 1.89-1.98.
# Breakdown: a closed 1h candle under 1.62, then short the retest. Entry 1.62-1.65, SL 1.735, TP1 1.50, TP2 1.41.
# A 1h close above 1.72 first: cap broken, no short (setup cancelled); next walls 1.89-1.98. Expires Mon 2026-12-07 08:00 WAT. Levels are judgment.
import json, os, time, urllib.request, datetime as dt
ST = "state/btwfix2.json"; START = 1796025600; EXP = 1796626800
s = json.load(open(ST)) if os.path.exists(ST) else {"l60": START, "a": False}
H = {"User-Agent": "curl/8.5.0"}
now = int(time.time())
g = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20))["data"]
W = dt.timezone(dt.timedelta(hours=1))
f = lambda t, n: dt.datetime.fromtimestamp(t, W).strftime("%a %H:%M") + "-" + dt.datetime.fromtimestamp(t + n, W).strftime("%H:%M WAT")
try: live = float(g("https://contract.mexc.com/api/v1/contract/ticker?symbol=BTW_USDT")["lastPrice"])
except Exception: live = None
if now < EXP and not s["a"]:
    d = g(f"https://contract.mexc.com/api/v1/contract/kline/BTW_USDT?interval=Min60&start={now - 12 * 3600}&end={now}")
    for t, c in zip(d["time"], d["close"]):
        if t < s["l60"] or t + 3600 > now: continue
        s["l60"] = t + 1
        if s["a"]: continue
        if c > 1.72:
            print(f"ALERT BREAK: BTW 1h candle {f(t, 3600)} closed at {c}, above 1.72. The cap broke, so no short; the next sell walls are 1.89-1.98. BTW range short cancelled."); s["a"] = True; s["cancel"] = True; continue
        if c < 1.62:
            print(f"ALERT SETUP SHORT: BTW lost the range. 1h candle {f(t, 3600)} closed at {c}, under 1.62. Short the retest, not the candle. Short plan: entry 1.62-1.65, SL 1.735, TP1 1.50, TP2 1.41."); s["a"] = True
json.dump(s, open(ST, "w"))
print("live", live if live else "?")

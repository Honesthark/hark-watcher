# BTW re-map (user "yes" + "add to watcher" 2026-12-24 08:55 WAT). BTW 1.037, 24h 0.776-1.3015 (wick 0.778 -> 1.30 on Dec 23 stopped both earlier setups).
# A bounce-fade: a closed 1h candle tags 1.17+ and closes back under 1.20 -> short. Entry 1.17-1.20, SL 1.25, TP1 1.04, TP2 0.95, 3x max. A 1h close above 1.25 cancels A.
# B breakdown: a closed 1h candle under 1.015 arms B (heads-up); then a closed 15m candle that wicks to 1.015+ and closes under 1.03 -> short.
#   Entry 1.015-1.03, SL 1.08, TP1 0.94, TP2 0.86, 2x max. A 1h close above 1.08 after arming cancels B.
# Expires Sun 2026-12-27 09:00 WAT. Levels are judgment.
import json, os, time, urllib.request, datetime as dt
ST = "state/btwfix3.json"; START = 1798095600; EXP = 1798358400
s = json.load(open(ST)) if os.path.exists(ST) else {"l15": START, "l60": START, "arm": False, "a": False, "b": False}
H = {"User-Agent": "curl/8.5.0"}
now = int(time.time())
g = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20))["data"]
W = dt.timezone(dt.timedelta(hours=1))
f = lambda t, n: dt.datetime.fromtimestamp(t, W).strftime("%a %H:%M") + "-" + dt.datetime.fromtimestamp(t + n, W).strftime("%H:%M WAT")
try: live = float(g("https://contract.mexc.com/api/v1/contract/ticker?symbol=BTW_USDT")["lastPrice"])
except Exception: live = None
if now < EXP and not (s["a"] and s["b"]):
    d = g(f"https://contract.mexc.com/api/v1/contract/kline/BTW_USDT?interval=Min60&start={now - 12 * 3600}&end={now}")
    for t, h, c in zip(d["time"], d["high"], d["close"]):
        if t < s["l60"] or t + 3600 > now: continue
        s["l60"] = t + 1
        if not s["a"]:
            if c > 1.25:
                print(f"INVALID: BTW 1h candle {f(t, 3600)} closed at {c}, above 1.25. Bounce-fade short (A) cancelled; breakdown (B) stays armed."); s["a"] = True
            elif h >= 1.17 and c < 1.20:
                print(f"ALERT SETUP SHORT: [Setup A, bounce-fade] BTW bounced to {h} and the 1h candle {f(t, 3600)} closed back at {c}, under 1.20. 3x max. Short plan: entry 1.17-1.20, SL 1.25, TP1 1.04, TP2 0.95."); s["a"] = True
        if not s["b"]:
            if s["arm"] and c > 1.08:
                print(f"INVALID: BTW 1h candle {f(t, 3600)} closed at {c}, back above 1.08. Breakdown short (B) cancelled."); s["b"] = True
            elif not s["arm"] and c < 1.015:
                s["arm"] = True; s["l15"] = t + 3600
                print(f"ALERT BREAK: BTW 1h candle {f(t, 3600)} closed at {c}, under 1.015. Setup B arms: short only on a retest of 1.015-1.03 that fails.")
    if s["arm"] and not s["b"]:
        d = g(f"https://contract.mexc.com/api/v1/contract/kline/BTW_USDT?interval=Min15&start={now - 6 * 3600}&end={now}")
        for t, h, c in zip(d["time"], d["high"], d["close"]):
            if t < s["l15"] or t + 900 > now: continue
            s["l15"] = t + 1
            if h >= 1.015 and c < 1.03:
                print(f"ALERT SETUP SHORT: [Setup B, breakdown retest] BTW retested {h} and the 15m candle {f(t, 900)} closed at {c}, under 1.03. 2x max. Short plan: entry 1.015-1.03, SL 1.08, TP1 0.94, TP2 0.86."); s["b"] = True; break
json.dump(s, open(ST, "w"))
print("live", live if live else "?")

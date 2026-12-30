# MAGMA long + short (user "add magma to watcher" + "long and short setup", 2026-12-30 09:18 WAT). MAGMA 4.40, 24h 0.93-5.198 (Upbit BTC/USDT listing pump Dec 29).
# Lower highs 4.777 / 4.889 under the 5.198 top; dip lows 3.61-3.73 (Dec 30 05:00-06:00), 3.34 overnight, 2.82 base.
# L pullback long: a closed 15m candle wicks to 3.85 or lower and closes back at 3.75+ -> long. Entry 3.75-3.85, SL 3.45, TP1 4.40, TP2 4.85. A 1h close under 3.45 cancels L.
# S rejection short: a closed 1h candle tags 4.95+ and closes back under 4.85 -> short. Entry 4.85-5.00, SL 5.35, TP1 4.40, TP2 3.85. A 1h close above 5.35 cancels S.
# Expires Sat 2027-01-02 09:00 WAT. Levels are judgment.
import json, os, time, urllib.request, datetime as dt
ST = "state/magmafix.json"; START = 1798617600; EXP = 1798876800
s = json.load(open(ST)) if os.path.exists(ST) else {"l15": START, "l60": START, "l": False, "s": False}
H = {"User-Agent": "curl/8.5.0"}
now = int(time.time())
g = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20))["data"]
W = dt.timezone(dt.timedelta(hours=1))
f = lambda t, n: dt.datetime.fromtimestamp(t, W).strftime("%a %H:%M") + "-" + dt.datetime.fromtimestamp(t + n, W).strftime("%H:%M WAT")
try: live = float(g("https://contract.mexc.com/api/v1/contract/ticker?symbol=MAGMA_USDT")["lastPrice"])
except Exception: live = None
if now < EXP and not (s["l"] and s["s"]):
    d = g(f"https://contract.mexc.com/api/v1/contract/kline/MAGMA_USDT?interval=Min60&start={now - 12 * 3600}&end={now}")
    for t, h, c in zip(d["time"], d["high"], d["close"]):
        if t < s["l60"] or t + 3600 > now: continue
        s["l60"] = t + 1
        if not s["l"] and c < 3.45:
            print(f"INVALID: MAGMA 1h candle {f(t, 3600)} closed at {c}, under 3.45. Pullback long cancelled."); s["l"] = True
        if not s["s"]:
            if c > 5.35:
                print(f"INVALID: MAGMA 1h candle {f(t, 3600)} closed at {c}, above 5.35. Rejection short cancelled."); s["s"] = True
            elif h >= 4.95 and c < 4.85:
                print(f"ALERT SETUP SHORT: [Rejection short] MAGMA tagged {h} and the 1h candle {f(t, 3600)} closed back at {c}, under 4.85. Short plan: entry 4.85-5.00, SL 5.35, TP1 4.40, TP2 3.85."); s["s"] = True
    if not s["l"]:
        d = g(f"https://contract.mexc.com/api/v1/contract/kline/MAGMA_USDT?interval=Min15&start={now - 6 * 3600}&end={now}")
        for t, l, c in zip(d["time"], d["low"], d["close"]):
            if t < s["l15"] or t + 900 > now: continue
            s["l15"] = t + 1
            if l <= 3.85 and c >= 3.75:
                print(f"ALERT SETUP LONG: MAGMA dipped to {l} and the 15m candle {f(t, 900)} closed back at {c}, holding 3.75. Long plan: entry 3.75-3.85, SL 3.45, TP1 4.40, TP2 4.85."); s["l"] = True; break
json.dump(s, open(ST, "w"))
print("live", live if live else "?")

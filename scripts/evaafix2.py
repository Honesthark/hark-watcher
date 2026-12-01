# EVAA short setups (user "yes" 2026-12-01 05:08 WAT). EVAA 12.96 at 05:07; double top 19.36/19.39, 1h under BOLL mid ~14.49,
# 15m shelf 13.6-14.4 broke 04:30, lower high 15.39 at 03:00, wick low 11.67. Funding +0.08%, team unlock Dec 1. Squeeze-fade: user's 2x cap.
# A (bounce fade): a closed red 15m candle that tagged 13.90+ and closed at or under 14.40. Entry 13.90-14.40, SL 15.45, TP1 12.00, TP2 10.40.
#   A 15m close above 15.45 first cancels A.
# B (breakdown): a closed 1h candle under 11.60, short the retest. Entry 11.60-11.90, SL 13.00, TP1 10.40, TP2 9.10.
# Expires Mon 2026-12-07 08:00 WAT. Levels are judgment.
import json, os, time, urllib.request, datetime as dt
ST = "state/evaafix2.json"; START = 1796098200; EXP = 1796626800
s = json.load(open(ST)) if os.path.exists(ST) else {"l15": START, "l60": START, "a": False, "b": False}
H = {"User-Agent": "curl/8.5.0"}
now = int(time.time())
g = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20))["data"]
W = dt.timezone(dt.timedelta(hours=1))
f = lambda t, n: dt.datetime.fromtimestamp(t, W).strftime("%a %H:%M") + "-" + dt.datetime.fromtimestamp(t + n, W).strftime("%H:%M WAT")
K = "https://contract.mexc.com/api/v1/contract/kline/EVAA_USDT?interval={}&start={}&end={}"
try: live = float(g("https://contract.mexc.com/api/v1/contract/ticker?symbol=EVAA_USDT")["lastPrice"])
except Exception: live = None
if now < EXP and not s["a"]:
    d = g(K.format("Min15", now - 6 * 3600, now))
    for t, o, h, c in zip(d["time"], d["open"], d["high"], d["close"]):
        if t < s["l15"] or t + 900 > now: continue
        s["l15"] = t + 1
        if s["a"]: continue
        if c > 15.45:
            print(f"ALERT BREAK: EVAA 15m candle {f(t, 900)} closed at {c}, above 15.45. The bounce-fade short is cancelled; the squeeze is back on."); s["a"] = True; s["cancel"] = True; continue
        if h >= 13.90 and c <= 14.40 and c < o:
            print(f"ALERT SETUP SHORT: [Bounce-fade short] EVAA bounced into 13.90-14.40 and the 15m candle {f(t, 900)} closed red at {c}. Short plan: entry 13.90-14.40, SL 15.45, TP1 12.00, TP2 10.40."); s["a"] = True
if now < EXP and not s["b"]:
    d = g(K.format("Min60", now - 12 * 3600, now))
    for t, c in zip(d["time"], d["close"]):
        if t < s["l60"] or t + 3600 > now: continue
        s["l60"] = t + 1
        if s["b"]: continue
        if c < 11.60:
            print(f"ALERT SETUP SHORT: [Breakdown short] EVAA lost 11.60. 1h candle {f(t, 3600)} closed at {c}. Short the retest, not the candle. Short plan: entry 11.60-11.90, SL 13.00, TP1 10.40, TP2 9.10."); s["b"] = True
json.dump(s, open(ST, "w"))
print("live", live if live else "?")

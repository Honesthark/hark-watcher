# EVAA squeeze-fade short (user "add both to the watcher" 2026-11-30 08:02 WAT). EVAA ~12.98 at 08:05 WAT after breaking the 12.02 high to 13.09 (short squeeze, whales selling). Re-levelled: the 05:55 plan (trigger 9.70, SL 12.30) was invalidated at the 07:00 close of 12.94.
# Breakdown: closed 1h candle closes under 11.40, then short the retest. Entry 11.20-11.40, SL 13.80, TP1 9.70, TP2 8.00.
# A 1h close above 13.80 before the trigger cancels it (squeeze still running). Expires Mon 2026-12-07 08:00 WAT (extended from Wed Dec 2 at the user's request, 2026-11-30 08:07 WAT).
import json, os, time, urllib.request, datetime as dt
ST = "state/evaafix.json"; START = 1796022000; EXP = 1796626800
s = json.load(open(ST)) if os.path.exists(ST) else {"l60": START - 3600, "a": False}
H = {"User-Agent": "curl/8.5.0"}
now = int(time.time())
g = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20))["data"]
W = dt.timezone(dt.timedelta(hours=1))
f = lambda t, n: dt.datetime.fromtimestamp(t, W).strftime("%a %H:%M") + "-" + dt.datetime.fromtimestamp(t + n, W).strftime("%H:%M WAT")
try: live = float(g("https://contract.mexc.com/api/v1/contract/ticker?symbol=EVAA_USDT")["lastPrice"])
except Exception: live = None
if now < EXP and not s["a"]:
    d = g(f"https://contract.mexc.com/api/v1/contract/kline/EVAA_USDT?interval=Min60&start={now - 12 * 3600}&end={now}")
    for t, c in zip(d["time"], d["close"]):
        if t < s["l60"] or t + 3600 > now: continue
        s["l60"] = t + 1
        if s["a"]: continue
        if c > 13.80:
            print(f"INVALID: 1h candle {f(t, 3600)} closed at {c}, above 13.80. EVAA squeeze-fade short cancelled; the squeeze is still running."); s["a"] = True; s["cancel"] = True; continue
        if c < 11.40:
            print(f"ALERT SETUP SHORT: Squeeze cracking. EVAA 1h candle {f(t, 3600)} closed at {c}, under 11.40. Short the retest, not the candle. Short plan: entry 11.20-11.40, SL 13.80, TP1 9.70, TP2 8.00."); s["a"] = True
json.dump(s, open(ST, "w"))
print("live", live if live else "?")

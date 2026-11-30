# FIGHT squeeze-fade short (user "add both to the watcher" 2026-11-30 08:02 WAT). FIGHT ~0.01364 after +225% day (short squeeze, funding +0.20%).
# Breakdown: closed 1h candle closes under 0.0120, then short the retest. Entry 0.0117-0.0120, SL 0.0170, TP1 0.0095, TP2 0.0080.
# A 1h close above 0.0170 before the trigger cancels it (squeeze still running). Expires Mon 2026-12-07 08:00 WAT (extended from Wed Dec 2 at the user's request, 2026-11-30 08:07 WAT).
import json, os, time, urllib.request, datetime as dt
ST = "state/fightfix.json"; START = 1796022000; EXP = 1796626800
s = json.load(open(ST)) if os.path.exists(ST) else {"l60": START - 3600, "a": False}
H = {"User-Agent": "curl/8.5.0"}
now = int(time.time())
g = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20))["data"]
W = dt.timezone(dt.timedelta(hours=1))
f = lambda t, n: dt.datetime.fromtimestamp(t, W).strftime("%a %H:%M") + "-" + dt.datetime.fromtimestamp(t + n, W).strftime("%H:%M WAT")
try: live = float(g("https://contract.mexc.com/api/v1/contract/ticker?symbol=FIGHT_USDT")["lastPrice"])
except Exception: live = None
if now < EXP and not s["a"]:
    d = g(f"https://contract.mexc.com/api/v1/contract/kline/FIGHT_USDT?interval=Min60&start={now - 12 * 3600}&end={now}")
    for t, c in zip(d["time"], d["close"]):
        if t < s["l60"] or t + 3600 > now: continue
        s["l60"] = t + 1
        if s["a"]: continue
        if c > 0.0170:
            print(f"INVALID: 1h candle {f(t, 3600)} closed at {c}, above 0.0170. FIGHT squeeze-fade short cancelled; the squeeze is still running."); s["a"] = True; s["cancel"] = True; continue
        if c < 0.0120:
            print(f"ALERT SETUP SHORT: Squeeze cracking. FIGHT 1h candle {f(t, 3600)} closed at {c}, under 0.0120. Short the retest, not the candle. Short plan: entry 0.0117-0.0120, SL 0.0170, TP1 0.0095, TP2 0.0080."); s["a"] = True
json.dump(s, open(ST, "w"))
print("live", live if live else "?")

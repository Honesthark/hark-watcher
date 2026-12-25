# Last month's winner short (user "add to the watcher" 2026-12-25 20:27 WAT).
# On the 1st (UTC month), find LAST month's top gainer among MEXC USDT perps (first daily open -> last daily close,
# listed the whole month, $5M+ monthly turnover). Scan is split across runs (300 contracts a run).
# 2026 check: 9 of 11 winners ended the next month down, but most spiked first (+24% to +275%), so never short the open.
# Trigger: a closed daily candle on days 3-7 back under this month's open. Entry = that close, SL +25%, TP1 -30%, TP2 -50%, 2x max.
# Void if price runs past 2x the month open or no trigger by day 7. 2026 test of this rule: 9 trades, 3 wins (POWER, AIOT, EVAA), 6 stopped, net about +41% price move.
# Prints "SYM <coin>" so run.py tracks the right coin.
import json, os, time, urllib.request, datetime as dt, concurrent.futures as cf
ST = "state/lastwin.json"
H = {"User-Agent": "curl/8.5.0"}
U = dt.timezone.utc
g = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=20))["data"]
now = int(time.time()); n = dt.datetime.now(U)
m0 = dt.datetime(n.year, n.month, 1, tzinfo=U); pm0 = (m0 - dt.timedelta(days=1)).replace(day=1)
key = m0.strftime("%Y-%m")
s = json.load(open(ST)) if os.path.exists(ST) else {}
if s.get("month") != key:
    s = {"month": key, "todo": None, "res": {}, "sym": None, "done": False, "told": False}


def fp(x):
    return f"{x:.8f}".rstrip("0").rstrip(".") if x < 0.01 else f"{x:.4g}" if x < 100 else f"{x:.2f}"


def mon(sym):
    for _ in range(2):
        try:
            d = g(f"https://contract.mexc.com/api/v1/contract/kline/{sym}?interval=Day1&start={int(pm0.timestamp())}&end={int(m0.timestamp()) - 1}")
            if not d.get("time") or d["time"][0] > pm0.timestamp() + 3600: return sym, None
            return sym, [d["open"][0], d["close"][-1], sum(d.get("amount", [0]))]
        except Exception:
            time.sleep(1)
    return sym, "retry"


if not s["sym"]:
    if s["todo"] is None:
        s["todo"] = [c["symbol"] for c in g("https://contract.mexc.com/api/v1/contract/detail")
                     if c.get("quoteCoin") == "USDT" and c.get("state") == 0 and c.get("futureType", 1) == 1]
    batch, rest = s["todo"][:300], s["todo"][300:]
    retry = []
    with cf.ThreadPoolExecutor(6) as ex:
        for sym, r in ex.map(mon, batch):
            if r == "retry": retry.append(sym)
            elif r: s["res"][sym] = r
    s["todo"] = rest + retry
    if not s["todo"] or len(retry) == len(batch) == len(s["todo"]):
        ok = {k: v for k, v in s["res"].items() if v[0] > 0 and v[2] >= 5e6}
        if ok:
            best = max(ok, key=lambda k: ok[k][1] / ok[k][0])
            s["sym"] = best; s["gain"] = (ok[best][1] / ok[best][0] - 1) * 100; s["res"] = {}

if s["sym"]:
    sym = s["sym"]; coin = sym.replace("_USDT", "")
    print("SYM", coin)
    try: live = float(g(f"https://contract.mexc.com/api/v1/contract/ticker?symbol={sym}")["lastPrice"])
    except Exception: live = None
    d = g(f"https://contract.mexc.com/api/v1/contract/kline/{sym}?interval=Day1&start={int(m0.timestamp())}&end={now}")
    if d.get("time"):
        mo = d["open"][0]; hi = max(d["high"])
        if not s["told"]:
            s["told"] = True
            print(f"ALERT BREAK: {coin} was last month's top MEXC gainer (+{s['gain']:.0f}%). This month's open is {fp(mo)}. Don't short the open: winners usually spike first. Short only if a day-3-to-7 candle closes back under {fp(mo)}: SL +25%, TP -30%/-50%, 2x max, small size.")
        if not s["done"]:
            day = (now - int(m0.timestamp())) // 86400
            for i, (t, c) in enumerate(zip(d["time"], d["close"])):
                if t + 86400 > now: continue
                h = max(d["high"][:i + 1])
                if h >= mo * 2:
                    print(f"ALERT BREAK: {coin} ran to {fp(h)}, over 2x this month's open {fp(mo)}. Last-winner short is void this month: skip it."); s["done"] = True; break
                if i < 2 or i > 6: continue   # days 1-2 are the usual spike; trigger only on days 3-7
                if c < mo:
                    print(f"ALERT SETUP SHORT: [Last month's winner, failed spike] {coin} was last month's top gainer (+{s['gain']:.0f}%), spiked to {fp(h)} and the day-{i + 1} candle closed back at {fp(c)}, under the month open {fp(mo)}. 2x max, small size: these wick hard. Short plan: entry {fp(c)}, SL {fp(c * 1.25)}, TP1 {fp(c * 0.7)}, TP2 {fp(c * 0.5)}.")
                    s["done"] = True; break
            if not s["done"] and day >= 7:
                print(f"ALERT BREAK: {coin} never closed a day back under the month open {fp(mo)} in week one. Last-winner short is off this month."); s["done"] = True
    print("live", fp(live) if live else "?")
json.dump(s, open(ST, "w"))

# RSI snap-back calls for MEXC Event Futures, BTC + ETH (user asked 2026-11-30 22:06 WAT).
# Same rules as the user's phone bot (rsi_bot.py): MEXC index 5-min, RSI14 <25 UP / >75 DOWN, 30-min expiry,
# one bet at a time per coin, skip RSI stuck past 25/75 for 3+ candles, skip weekdays 8:00-10:30 New York,
# trend filter (>2% from 2-day EMA576 -> only bet with the trend), ETH pauses 12h after 4 losses.
# Every call is sent, even late (GitHub runs can lag); a late call says how many minutes late. No sizing.
# Prints one line per message: RSI5 <json string>. State: state/rsi5.json.
import json, os, time, datetime as dt, urllib.request

ST = "state/rsi5.json"
COINS = ("BTC", "ETH")
RSI_LEN, LOW, HIGH, EXPIRY, STUCK = 14, 25, 75, 30, 3
PAUSE_AFTER = {"BTC": 0, "ETH": 4}; PAUSE_H = 12
EMA, TPCT = 576, 2.0
CATCHUP = 2 * 3600   # after downtime, replay missed candles up to 2h back
W = dt.timezone(dt.timedelta(hours=1))
KL = "https://contract.mexc.com/api/v1/contract/kline/index_price/{}_USDT?interval=Min5&start={}&end={}"


def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "curl/8.5.0"}), timeout=20))


def us_summer(u):
    y = u.year
    def nth_sun(m, n):
        d = dt.datetime(y, m, 1, tzinfo=dt.timezone.utc)
        return d + dt.timedelta(days=(6 - d.weekday()) % 7 + 7 * (n - 1))
    return nth_sun(3, 2) + dt.timedelta(hours=7) <= u < nth_sun(11, 1) + dt.timedelta(hours=6)


def blocked(sec):
    w = dt.datetime.fromtimestamp(sec, W)
    s = (13 if us_summer(w.astimezone(dt.timezone.utc)) else 14) * 60
    m = w.hour * 60 + w.minute
    return w.weekday() < 5 and s <= m < s + 150


def rsi(c):
    out = [50.0] * len(c)
    if len(c) <= RSI_LEN: return out
    ag = sum(max(c[i] - c[i - 1], 0) for i in range(1, RSI_LEN + 1)) / RSI_LEN
    al = sum(max(c[i - 1] - c[i], 0) for i in range(1, RSI_LEN + 1)) / RSI_LEN
    for i in range(RSI_LEN + 1, len(c)):
        d = c[i] - c[i - 1]
        ag = (ag * (RSI_LEN - 1) + max(d, 0)) / RSI_LEN
        al = (al * (RSI_LEN - 1) + max(-d, 0)) / RSI_LEN
        out[i] = 100.0 if al == 0 else 100 - 100 / (1 + ag / al)
    return out


def ema_all(c):
    k = 2 / (EMA + 1); e = [c[0]]
    for p in c[1:]: e.append(e[-1] + k * (p - e[-1]))
    return e


hm = lambda t: dt.datetime.fromtimestamp(t, W).strftime("%H:%M")
emit = lambda s: print("RSI5 " + json.dumps(s))


def late_tag(close_sec, now):
    m = int((now - close_sec) // 60)
    return (f"\n⚠️ LATE by {m} min (signal {hm(close_sec)} WAT). Check price before entering." if m >= 3 else ""), m


s = json.load(open(ST)) if os.path.exists(ST) else {}
now = int(time.time())
for coin in COINS:
    c = s.setdefault(coin, {"last": 0, "open": None, "run": 0, "paused": 0})
    try:
        d = get(KL.format(coin, now - 300 * 1500, now))["data"]
    except Exception as e:
        print("rsi5 fetch", coin, e); continue
    bars = [(t + 300, float(p)) for t, p in zip(d["time"], d["close"]) if t + 300 <= now]
    if len(bars) < EMA + 50: print("rsi5 short data", coin); continue
    T = [b[0] for b in bars]; P = [b[1] for b in bars]; R = rsi(P); E = ema_all(P); idx = {t: j for j, t in enumerate(T)}
    if not c["last"]: c["last"] = T[-1]; print("rsi5 init", coin, hm(T[-1])); continue
    c["last"] = max(c["last"], now - CATCHUP)
    for j, t in enumerate(T):
        if t <= c["last"]: continue
        # settle an open bet whose expiry candle has closed
        o = c["open"]
        if o and t >= o["exp"]:
            x = idx.get(o["exp"]); ex = P[x] if x is not None else P[j]
            res = "DRAW" if ex == o["entry"] else ("WIN" if (ex > o["entry"]) == (o["bet"] == "UP") else "LOSS")
            if res == "WIN": c["run"] = 0
            elif res == "LOSS": c["run"] += 1
            msg = f"{'✅' if res == 'WIN' else '❌' if res == 'LOSS' else '➖'} {coin} · {res}\n{'🟢' if o['bet'] == 'UP' else '🔴'} {o['bet']} {o['entry']:,.2f} → {ex:,.2f} ({hm(o['exp'])} WAT)"
            if PAUSE_AFTER[coin] and c["run"] >= PAUSE_AFTER[coin]:
                c["paused"] = o["exp"] + PAUSE_H * 3600; c["run"] = 0
                msg += f"\n⏸ {PAUSE_AFTER[coin]} losses in a row: {coin} paused until {hm(c['paused'])} WAT"
            emit(msg); c["open"] = None
        c["last"] = t
        if c["open"] or t < c["paused"] or blocked(t) or j < EMA: continue
        r = R[j]
        if r < LOW: bet, ext = "UP", (lambda v: v < LOW)
        elif r > HIGH: bet, ext = "DOWN", (lambda v: v > HIGH)
        else: continue
        if all(ext(v) for v in R[j - STUCK + 1:j + 1]): continue
        pct = (P[j] / E[j] - 1) * 100; dr = "UP" if E[j] >= E[j - 12] else "DOWN"
        if abs(pct) > TPCT and bet != dr: continue
        exp = t + EXPIRY * 60
        c["open"] = {"bet": bet, "entry": P[j], "exp": exp, "t": t}
        tag, m = late_tag(t, now)
        emit(f"{'🟢' if bet == 'UP' else '🔴'} {coin} · BET {bet}\n📌 RSI snap-back · MEXC Event Futures · Watcher\n━━━━━━━━━━━━\n"
             f"💲 Price   {P[j]:,.2f}\n📉 RSI     {r:.1f} ({'oversold' if bet == 'UP' else 'overbought'}, 5-min)\n"
             f"{'📈' if dr == 'UP' else '📉'} Trend   {'STRONG' if abs(pct) > TPCT else 'mild'} {dr} · {pct:+.1f}% vs 2-day avg\n"
             f"🕒 Signal  {hm(t)} WAT · sent {hm(now)} WAT\n⏱ Expiry  {EXPIRY} min · ends {hm(exp)} WAT\n━━━━━━━━━━━━"
             + (tag if tag else "\n✅ On time. Enter within 1-2 min.")
             + ("\n⛔ Already expired: shown for the record only." if now >= exp else ""))
json.dump(s, open(ST, "w"))

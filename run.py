# Hark Watcher: runs the alert scripts and sends Nox-style messages to Telegram.
import json, os, re, subprocess, sys, time, urllib.parse, urllib.request

TOKEN = os.environ.get("TG_TOKEN", "")
CHAT = "6335292530"  # @Bbyboss22 private chat with @Harkwatch_bot
_ENVCHAT = os.environ.get("TG_CHAT", "")
DRY = "--dry" in sys.argv
if not DRY and not (TOKEN and CHAT): sys.exit("TG_TOKEN / TG_CHAT secret missing")
RL = "state/ratelimit.json"
rl = json.load(open(RL)) if os.path.exists(RL) else {}
FOOT = "Not a trade signal on its own. MEXC data; Bybit may differ."
NOTE = {"AIN": "AIN wicks 15-20% in an hour.", "Q": "Q is a low-cap pump coin with huge wicks.",
        "BTW": "BTW has a thin book and huge wicks.", "IRYS": "IRYS has very thin books and huge wicks.",
        "EVAA": "EVAA just wicked +23% in one hour, so stops can get run.",
        "STRK": "STRK has a big unlock around Nov 13-15 and 30M just hit Bybit, but rallies on news can be sharp.",
        "AKE": "AKE dumped ~50% on Nov 20 and ~2.1B unlocks Nov 21; funding is negative, so short squeezes are violent.",
        "CLANKER": "CLANKER ran +35% in a day, so swings and squeezes are violent.",
        "UAI": "UAI more than doubled today and 3.9M just hit Gate + MEXC, so wicks both ways are violent.",
        "BIRB": "BIRB is up ~30% today and 2M (~$219k) just went into Gate, so expect sell pressure and squeezes (funding negative).",
        "KOR": "KOR is a fresh listing down ~70% with a thin book, so wicks of 20% happen."}


def send(text):
    if DRY or not TOKEN:
        print("---\n" + text); return
    data = urllib.parse.urlencode({"chat_id": CHAT, "text": text, "disable_web_page_preview": "true"}).encode()
    for _ in range(2):
        try:
            r = json.load(urllib.request.urlopen(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data, timeout=20))
            print("sent ok", r.get("ok"), "bot", r["result"]["from"].get("username"), "chat", str(r["result"]["chat"]["id"])[-3:], "envchat", _ENVCHAT[-3:]); return
        except Exception as e:
            print("send failed", e); time.sleep(3)


def run(cmd, timeout=150, tries=2):
    for _ in range(tries):
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired as e:
            print(cmd, "timed out"); out = e.stdout or ""
            return out.decode() if isinstance(out, bytes) else out
        if p.returncode == 0: return p.stdout
        print(cmd, "failed:", p.stderr[-400:]); time.sleep(5)
    return ""


def allow(key, hours):
    now = time.time()
    if now - rl.get(key, 0) < hours * 3600: return False
    rl[key] = now; return True


LINE = "━━━━━━━━━━━━"


def card(head, sub, rows, why="", risk="", tail=""):
    w = max(len(k) for k, _ in rows) if rows else 0
    out = [head] + ([sub] if sub else []) + [LINE]
    out += [f"{k.ljust(w)}  {v}" for k, v in rows]
    sz = size_line(rows)
    if sz: out += sz
    if sz and loss_streak() >= 3: out.append(f"🛑 {loss_streak()} losses in a row today: sit out till tomorrow. Not counted in the tally.")
    out.append(LINE)
    if why: out.append(f"📊 {why}")
    if risk: out.append(f"❗️ {risk}")
    if tail: out.append(tail)
    return "\n".join(out)


MARGIN, LEV = 1.0, 10   # user's standard: $1 margin, cross (set 2026-11-05)
LEV50 = ("NVDA", "NVIDIA", "BTC", "ETH")   # user trades these at 50x, everything else at 10x


def lev(sym):
    return 50 if any(re.search(r"\b" + k + r"\b", str(sym)) for k in LEV50) else LEV


def _first(v):
    m = re.search(r"[0-9]*\.?[0-9]+(?:e-?\d+)?", str(v))
    return float(m.group(0)) if m else None


def usd(pct, L=LEV):
    """2026-11-06: user sets own margin and leverage. Results are now the price move in %, before leverage (L ignored)."""
    return pct


def size_line(rows, L=LEV):
    d = {k.split()[-1]: v for k, v in rows}
    e, sl, t1 = _first(d.get("Entry")), _first(d.get("Stop")), _first(d.get("TP1"))
    if not e or not sl or not t1: return []
    sp, tp = abs(sl - e) / e * 100, abs(t1 - e) / e * 100
    return [f"📏 Stop −{sp:.1f}% · TP1 +{tp:.1f}% (price move)"]


PNL = "state/pnl.json"
pnl = json.load(open(PNL)) if os.path.exists(PNL) else []


def _today():
    day0 = time.time() - (time.time() + 3600) % 86400   # midnight WAT
    return [x for x in pnl if x["t"] >= day0 and not x.get("sitout")]


def loss_streak():
    # a win (any closed trade in profit, or an open trade that already hit TP1) resets the streak, sit-out trades included
    day0 = time.time() - (time.time() + 3600) % 86400
    allx = [x for x in pnl if x["t"] >= day0]
    last_loss = max([x["t"] for x in allx if x["usd"] < 0], default=0)
    try:
        if any(t.get("tp1hit") and t.get("t", 0) > last_loss for t in trades): return 0
    except NameError: pass
    n = 0
    for x in reversed(allx):
        if x["usd"] < 0: n += 1
        else: break
    return n


def book(tr, usd_res, outcome):
    so = bool(tr.get("sitout"))
    pnl.append({"sym": tr["sym"], "label": tr["label"], "t": int(time.time()), "usd": round(usd_res, 3), "pct": round(usd_res, 3), "res": outcome, "sitout": so})
    json.dump(pnl, open(PNL, "w"))
    td = [x for x in _today() if "pct" in x]
    if so: return f"🚫 Sit-out trade, not counted in today's total.\n📒 Today: {sum(1 for x in td if x['usd'] > 0)}W-{sum(1 for x in td if x['usd'] < 0)}L · {sum(x['pct'] for x in td):+.2f}% price move"
    w = sum(1 for x in td if x["usd"] > 0); l = sum(1 for x in td if x["usd"] < 0)
    return f"📒 Today (half off at TP1): {w}W-{l}L · {sum(x['pct'] for x in td):+.2f}% price move"


def bar(p):
    n = max(0, min(10, round(p / 10)))
    return "▰" * n + "▱" * (10 - n)


def board(sym, rows):
    out = [f"📋 {sym} WHALE BOARD · {len(rows)} wallets", LINE]
    ts = tn = 0; sellers = 0
    for i, (w, st, nw) in enumerate(rows, 1):
        ts += st; tn += nw; short = f"{w[:6]}…{w[-4:]}"
        if st <= 0:
            out.append(f"⚪ {i} · {short} · empty"); continue
        sold = st - nw; kept = nw / st * 100
        if sold > 1e6:
            sellers += 1
            out.append(f"🔴 {i} · {short}\n     {fmt(nw)} ({nw/1e9:.2f}%) · sold {fmt(sold)}\n     {bar(kept)} {kept:.0f}% left")
        else:
            out.append(f"🟢 {i} · {short} · {fmt(nw)} ({nw/1e9:.2f}%) · 100%")
    out += [LINE, f"🔴 Sold: {sellers} of {len(rows)} · 🟢 Holding: {sum(1 for _, st, nw in rows if st > 0 and st - nw <= 1e6)}",
            f"📦 Left: {tn/1e9:.2f}B ({tn/1e9:.2f}% supply) · kept {tn/ts*100:.1f}%", f"💸 Sold so far: {fmt(ts - tn)}"]
    return "\n".join(out)


def raw(pat, text):
    m = re.search(pat + r"\s*~?\s*([0-9]*\.?[0-9]+(?:\s*-\s*[0-9]*\.?[0-9]+)?)", text, re.I)
    return m.group(1).replace(" ", "") if m else "?"


def fmt(n):
    n = float(n)
    return f"{n/1e9:.2f}B" if n >= 1e9 else f"{n/1e6:.2f}M" if n >= 1e6 else f"{n/1e3:.1f}k" if n >= 1e3 else f"{n:.0f}"


# ---- trade tracker: follow every signal sent until TP2, SL or 48h ----
TR = "state/trades.json"
trades = json.load(open(TR)) if os.path.exists(TR) else []


def num(pat, text):
    m = re.search(pat + r"\s*~?\s*([0-9]*\.?[0-9]+(?:e-?\d+)?)", text, re.I)
    return float(m.group(1)) if m else None


MULTI = {"scripts/evaafix2.py", "scripts/btwfix3.py"}   # 2026-12-01: fixed setups that may run beside another open trade on the same coin (dup check by label)


def track(sym, label, text, side="SHORT", multi=False):
    e, sl, t1, t2 = num(r"entry", text), num(r"(?:SL|stop)(?: above)?", text), num(r"TP1", text), num(r"TP2", text)
    if None in (e, sl, t1, t2): print("track skip", sym); return
    if any(t["sym"] == sym and t.get("side", "SHORT") == side and (not multi or t["label"] == label) for t in trades): print("already tracking", sym); return
    trades.append({"sym": sym, "label": label, "side": side, "entry": e, "sl": sl, "tp1": t1, "tp2": t2,
                   "t": time.time(), "chk": time.time(), "tp1hit": False, "sitout": loss_streak() >= 3})


def kl(sym, since):
    u = f"https://contract.mexc.com/api/v1/contract/kline/{sym}_USDT?interval=Min5&start={int(since)}"
    d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "curl/8.5.0"}), timeout=20))["data"]
    return list(zip(d["time"], d["high"], d["low"], d["close"]))


def check_trades():
    keep = []
    for tr in trades:
        if tr["chk"] > time.time(): tr["chk"] = tr["t"]   # guard: a bad future timestamp froze NVDA tracking (Nov 5)
        try:
            ks = [k for k in kl(tr["sym"], tr["chk"] - 300) if k[0] + 300 > tr["chk"] and k[0] <= time.time()]
            if tr.get("exp"): ks = [k for k in ks if k[0] < tr["exp"]]   # 2026-11-06: ignore candles after the time exit (a late run must not score TP/SL after expiry)
        except Exception as ex:
            print("tracker", tr["sym"], ex); keep.append(tr); continue
        done = False; last = ks[-1][3] if ks else "?"
        d = -1 if tr.get("side", "SHORT") == "SHORT" else 1
        stop = tr["entry"] if tr["tp1hit"] else tr["sl"]
        pc = lambda v: abs(v - tr['entry']) / tr['entry'] * 100
        def dur(ts):
            m = max(1, int((min(time.time(), ts + 300) - tr["t"]) // 60))
            return f"{m} mins" if m < 60 else f"{m // 60}h {m % 60}m"
        for ts, h, l, c in ks:
            if (d == -1 and h >= stop) or (d == 1 and l <= stop):
                if tr["tp1hit"]:
                    r_ = 0.5 * usd(pc(tr['tp1']), lev(tr['sym']))
                    send(f"➖ {tr['sym']} · BREAKEVEN\n{tr['label']}\nBack to entry {tr['entry']} after TP1\n✅ TP1 profit kept · trade closed\n📈 {r_:+.2f}% price move\n💲 Now {last}\n⏱ Trade time: {dur(ts)}\n" + book(tr, r_, "BE"))
                else:
                    r_ = usd(-pc(tr['sl']), lev(tr['sym']))
                    send(f"❌ {tr['sym']} · STOP HIT\n{tr['label']}\n🔴 Stop {tr['sl']} (−{pc(tr['sl']):.1f}% before leverage)\nEntry was {tr['entry']} · trade closed\n📈 {r_:+.2f}% price move\n💲 Now {last}\n⏱ Trade time: {dur(ts)}\n" + book(tr, r_, "SL"))
                done = True; break
            if not tr["tp1hit"] and ((d == -1 and l <= tr["tp1"]) or (d == 1 and h >= tr["tp1"])):
                tr["tp1hit"] = True; stop = tr["entry"]
                send(f"✅ {tr['sym']} · TP1 HIT\n{tr['label']}\n🟢 TP1 {tr['tp1']} (+{pc(tr['tp1']):.1f}% before leverage)\n👉 Take partial profit, move stop to entry {tr['entry']}\n🎯 Next: TP2 {tr['tp2']}\n💲 Now {last}\n⏱ Trade time: {dur(ts)}")
            if tr["tp1hit"] and ((d == -1 and l <= tr["tp2"]) or (d == 1 and h >= tr["tp2"])):
                r_ = 0.5 * usd(pc(tr['tp1']), lev(tr['sym'])) + 0.5 * usd(pc(tr['tp2']), lev(tr['sym']))
                send(f"🎯 {tr['sym']} · TP2 HIT\n{tr['label']}\n🟢 TP2 {tr['tp2']} (+{pc(tr['tp2']):.1f}% before leverage)\n🏁 Trade complete\n📈 {r_:+.2f}% price move\n💲 Now {last}\n⏱ Trade time: {dur(ts)}\n" + book(tr, r_, "TP2"))
                done = True; break
        if ks: tr["chk"] = min(ks[-1][0], time.time())
        if not done and tr.get("exp") and time.time() >= tr["exp"]:
            xs = [k for k in ks if k[0] + 300 <= tr["exp"] + 60]
            if xs: last = xs[-1][3]   # exit price = close of the 5m candle at the exit time, not the price when this run got to it
            gain = (float(last) - tr["entry"]) / tr["entry"] * 100 * d if last != "?" else 0
            r_ = (0.5 * usd(pc(tr['tp1']), lev(tr['sym'])) + 0.5 * usd(gain, lev(tr['sym']))) if tr["tp1hit"] else usd(gain, lev(tr['sym']))
            xt = time.strftime("%H:%M", time.gmtime(tr["exp"] + 3600)); late = time.time() > tr["exp"] + 600
            send(f"⏰ {tr['sym']} · TIME EXIT\n{tr['label']}\n👉 Exit time {xt} WAT: close the trade\n🚪 Exit price {last} (entry {tr['entry']})\n{'🟢' if gain >= 0 else '🔴'} {gain:+.2f}% before leverage\n📈 {r_:+.2f}% price move" + (f"\n⚠️ Sent late: the watcher was down at {xt}." if late else "") + "\n" + book(tr, r_, "TIME")); done = True
        if not done and time.time() - tr["t"] > 48 * 3600:
            g2 = (float(last) - tr["entry"]) / tr["entry"] * 100 * d if last != "?" else 0
            r_ = (0.5 * usd(pc(tr['tp1']), lev(tr['sym'])) + 0.5 * usd(g2, lev(tr['sym']))) if tr["tp1hit"] else usd(g2, lev(tr['sym']))
            send(f"⌛ {tr['sym']} · EXPIRED\n{tr['label']}\nNo TP2 or stop in 48h · stopped tracking\n📈 {r_:+.2f}% price move if closed now\n💲 Now {last}\n" + book(tr, r_, "EXP")); done = True
        if not done: keep.append(tr)
    trades[:] = keep


def flip_close(sym, side, live, why):
    """2026-11-07 (user): a new setup the other way on a coin closes the open opposite trade. Ping to close it, book it at the current price."""
    keep = []
    for tr in trades:
        if tr["sym"] != sym or tr.get("side", "SHORT") == side: keep.append(tr); continue
        d = -1 if tr.get("side", "SHORT") == "SHORT" else 1
        try: px = float(live)
        except Exception: keep.append(tr); continue
        gain = (px - tr["entry"]) / tr["entry"] * 100 * d
        t1 = abs(tr["tp1"] - tr["entry"]) / tr["entry"] * 100
        r_ = 0.5 * t1 + 0.5 * gain if tr["tp1hit"] else gain
        m = max(1, int((time.time() - tr["t"]) // 60)); du = f"{m} mins" if m < 60 else f"{m // 60}h {m % 60}m"
        send(f"🔁 {sym} · CLOSE YOUR {tr.get('side', 'SHORT')}\n{tr['label']}\n👉 A {side} setup just fired ({why}), so close the {tr.get('side', 'SHORT').lower()} now\n🚪 Close at ~{live} (entry {tr['entry']})\n{'🟢' if gain >= 0 else '🔴'} {gain:+.2f}% before leverage\n📈 {r_:+.2f}% price move\n⏱ Trade time: {du}\n" + book(tr, r_, "FLIP"))
    trades[:] = keep


# 2026-11-07 (user): trades the user takes themselves. Hark writes state/manual.json
# [{"sym","side","entry","sl","tp1","tp2","note"}]; the bot tracks each one like its own and pings TP/stop.
MAN = "state/manual.json"
if os.path.exists(MAN):
    for m in json.load(open(MAN)):
        sd = m.get("side", "SHORT").upper(); n0 = len(trades)
        track(m["sym"], "Your trade" + (f", {m['note']}" if m.get("note") else ""), f"entry {m['entry']} SL {m['sl']} TP1 {m['tp1']} TP2 {m['tp2']}", sd)
        if len(trades) > n0:
            send(f"👀 {m['sym']} · TRACKING YOUR {sd}\n🚪 Entry {m['entry']}\n🛑 Stop {m['sl']}\n🎯 TP1 {m['tp1']} · TP2 {m['tp2']}\n🔔 I'll ping you at TP or stop.")
        else:
            send(f"⚠️ {m['sym']} · COULDN'T TRACK YOUR {sd}\nThe bot already has an open {sd.lower()} on {m['sym']}, and it follows that one instead.")
    os.remove(MAN)

# 2026-11-07 (user): fixed setups that never trigger but run to TP1 anyway send one "missed entry" alert.
# script -> [(state flag that is True once the setup fired or was cancelled, side, TP1, setup name, entry zone)]
MISS = {"scripts/ainfix.py": [("a", "SHORT", 0.112, "Setup A", "0.128-0.132"), ("b", "SHORT", 0.095, "Setup B", "0.103-0.105")],
        "scripts/birbfix.py": [("a", "SHORT", 0.1055, "Setup A", "0.115-0.116"), ("b", "SHORT", 0.0975, "Setup B", "0.103-0.105")],
        "scripts/akefix.py": [("done", "SHORT", 0.0041, "Fixed short", "0.0044-0.0045")],
        "scripts/korfix.py": [("done", "SHORT", 0.0027, "Fixed short", "0.0029-0.00305")],
        "scripts/claudiafix.py": [("b", "SHORT", 0.0060, "Breakdown short", "0.0068-0.0069")],
        "scripts/korfix2.py": [("done", "SHORT", 0.00090, "Breakdown short", "0.00097-0.000985")],
        "scripts/jctfix.py": [("done", "SHORT", 0.0130, "Squeeze-fade short", "0.0145-0.0150")],
        "scripts/korfix3.py": [("b", "SHORT", 0.00110, "Breakdown short", "0.00121-0.00123")],
        "scripts/mstrfix.py": [("a", "SHORT", 120, "Rejection short", "124-125")],
        "scripts/jctfix2.py": [("a", "SHORT", 0.0042, "Rejection short", "0.0047-0.0049")],
        "scripts/btwfix.py": [("a", "SHORT", 0.80, "Bounce short", "0.87-0.89")],
        "scripts/agtfix.py": [("a", "SHORT", 0.0475, "Pullback short", "0.052-0.054")],
        "scripts/akefix2.py": [("a", "SHORT", 0.0060, "Fade short", "0.0066-0.0068")],
        "scripts/akefix3.py": [("a", "SHORT", 0.0078, "Rejection short", "0.0097-0.0100")],
        "scripts/akefix4.py": [("a", "SHORT", 0.0050, "Bounce-fail short", "0.0062-0.0064"), ("b", "SHORT", 0.0042, "Breakdown short", "0.0049-0.0050")],
        "scripts/akefix5.py": [("a", "SHORT", 0.0050, "Breakdown short", "0.0059-0.0060")],
        "scripts/evaafix.py": [("a", "SHORT", 9.70, "Squeeze-fade short", "11.20-11.40")],
        "scripts/fightfix.py": [("a", "SHORT", 0.0095, "Squeeze-fade short", "0.0117-0.0120")],
        "scripts/btwfix2.py": [("a", "SHORT", 1.50, "Range-break short", "1.62-1.65")],
        "scripts/evaafix2.py": [("a", "SHORT", 12.00, "Bounce-fade short", "13.90-14.40"), ("b", "SHORT", 10.40, "Breakdown short", "11.60-11.90")],
        "scripts/btwfix3.py": [("b", "SHORT", 0.94, "Setup B, breakdown retest", "1.015-1.03")]}
MS = "state/missed.json"
missed = json.load(open(MS)) if os.path.exists(MS) else []


def check_missed(sym, script, live):
    for flag, side, tp1, name, zone in MISS.get(script, []):
        key = f"{script}:{flag}"
        if key in missed: continue
        try:
            stf = re.search(r'ST = "([^"]+)"', open(script.split()[0]).read()).group(1)
            st = json.load(open(stf)); px = float(live)
        except Exception: continue
        if st.get(flag): continue
        if (side == "SHORT" and px <= tp1) or (side == "LONG" and px >= tp1):
            missed.append(key)
            send(f"⏭ {sym} · MISSED ENTRY\n📌 {name} ({side.lower()})\nPrice never came back to the {zone} entry, and it's already past TP1 {tp1}\n💲 Now {live}\n👉 Don't chase it. The setup stays armed in case it does retest.")
    json.dump(missed, open(MS, "w"))


OB = "state/outbox.json"
if os.path.exists(OB):
    for m in json.load(open(OB)): send(m)
    os.remove(OB)

check_trades()


# ---- setup watchers ----
# All setup levels follow price (scripts/autolv.py, 2026-11-04). auto.py SYM = levels only; ake/btw/strk add their extras.
WATCH = [("AIN", "scripts/auto.py AIN"), ("Q", "scripts/auto.py Q"), ("BTW", "scripts/btw.py"), ("IRYS", "scripts/auto.py IRYS"),
         ("EVAA", "scripts/auto.py EVAA"), ("AKE", "scripts/ake.py"), ("AKE", "scripts/akefix.py"), ("AIN", "scripts/ainfix.py"), ("STRK", "scripts/strk.py"), ("CLANKER", "scripts/auto.py CLANKER"), ("KOR", "scripts/auto.py KOR"), ("BIRB", "scripts/auto.py BIRB"), ("BIRB", "scripts/birbfix.py"), ("UAI", "scripts/uaifix.py"), ("KOR", "scripts/korfix.py"), ("CLAUDIA", "scripts/claudiafix.py"), ("KOR", "scripts/korfix2.py"), ("JCT", "scripts/jctfix.py"), ("KOR", "scripts/korfix3.py"), ("NVIDIA", "scripts/nvdafix.py"), ("MSTRSTOCK", "scripts/mstrfix.py"), ("JCT", "scripts/jctfix2.py"), ("BTW", "scripts/btwfix.py"), ("AGT", "scripts/agtfix.py"), ("AKE", "scripts/akefix2.py"), ("AKE", "scripts/akefix3.py"), ("AKE", "scripts/akefix4.py"), ("AKE", "scripts/akefix5.py"), ("EVAA", "scripts/evaafix.py"), ("FIGHT", "scripts/fightfix.py"), ("BTW", "scripts/btwfix2.py"), ("EVAA", "scripts/evaafix2.py"), ("BTW", "scripts/btwfix3.py"), ("LASTWIN", "scripts/lastwinfix.py"), ("MAGMA", "scripts/magmafix.py"), ("MICRON", "scripts/stk1120.py MU"), ("SEAGATE", "scripts/stk1120.py STX"), ("WDC", "scripts/stk1120.py WDC"), ("LUMENTUM", "scripts/stk1120.py LITE"), ("AMD", "scripts/stk1120.py AMD"),
         ("AIN", "scripts/wallet.py AIN"), ("BTW", "scripts/wallet.py BTW"), ("UAI", "scripts/wallet.py UAI"), ("JCT", "scripts/wallet.py JCT"), ("H", "scripts/wallet.py H")]  # whale-wallet watches added 2026-11-05
# 2026-12-11 (user): BTW "thin float gone" alert, Nox-style. Fires when supply is hitting exchanges (whale wallet sells, or
# exchange deposits stack to $750k+ or 3+ in 6h) AND price is near its high or stalling on heavy volume. One card per 6h.
BF = "state/btwfloat.json"
def btw_float_event(kind, usd_v):
    ev = json.load(open(BF)) if os.path.exists(BF) else []
    ev.append({"t": time.time(), "k": kind, "usd": float(usd_v)}); json.dump(ev[-200:], open(BF, "w"))
def check_btw_float():
    try:
        ev = [e for e in (json.load(open(BF)) if os.path.exists(BF) else []) if e["t"] > time.time() - 6 * 3600]
        dep = [e for e in ev if e["k"] == "DEPOSIT"]; wh = [e for e in ev if e["k"] == "WHALE"]
        dusd = sum(e["usd"] for e in dep)
        supply = bool(wh) or dusd >= 750000 or len(dep) >= 3
        if not supply: return
        g = lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"user-agent": "curl/8.5.0"}), timeout=20))
        t = g("https://contract.mexc.com/api/v1/contract/ticker?symbol=BTW_USDT")["data"]
        px, hi = float(t["lastPrice"]), float(t["high24Price"])
        now = int(time.time()); k = g(f"https://contract.mexc.com/api/v1/contract/kline/BTW_USDT?interval=Min60&start={now-26*3600}&end={now}")["data"]
        am, o, c = k["amount"], k["open"], k["close"]
        avg = sum(am[-25:-1]) / max(1, len(am[-25:-1])); lv, lchg = am[-2], (c[-2] / o[-2] - 1) * 100
        near = px >= hi * 0.90; stall = avg > 0 and lv >= 2 * avg and abs(lchg) < 1.5
        if not (near or stall) or not allow("btwfloat", 6): return
        why = []
        if wh: why.append(f"🐋 Whale wallet sold {len(wh)}x (~${sum(e['usd'] for e in wh):,.0f})")
        if dep: why.append(f"📥 {len(dep)} exchange deposits, ~${dusd:,.0f} in 6h")
        if near: why.append(f"📍 Price {px} is {(1-px/hi)*100:.1f}% under the 24h high {hi}")
        if stall: why.append(f"🧱 Last 1h: {lv/avg:.1f}x normal volume but only {lchg:+.1f}%, so it's stalling")
        send("⚠️ BTW · THIN FLOAT GONE?\n\n" + "\n".join(why) +
             "\n\nLocked supply is reaching exchanges near the top, which is how EVAA's run ended. Not a sell signal alone: wait for a 1h close back under the breakout before any fade.")
        json.dump(rl, open(RL, "w"))
    except Exception as e: print("btwfloat err", e)

def setups():
    for sym, script in WATCH:
        out = run(["python3"] + script.split())
        _sm = re.search(r"^SYM (\S+)", out, re.M)   # 2026-12-25: scripts that pick their own coin (lastwinfix.py)
        if _sm: sym = _sm.group(1)
        elif sym == "LASTWIN": continue
        live = next((l.split()[1] for l in out.splitlines() if l.startswith("live ")), "?")
        check_missed(sym, script, live)
        whale = []
        for l in out.splitlines():
            if l.startswith("BOARD ") and whale:
                whale[-1] += "\n\n" + board(sym, json.loads(l[6:])); continue
            if l.startswith("live") or l.startswith("BOARD "): continue
            if l.startswith("GAS "):  # 2026-11-11: gas-funding warning for never-used holder wallets
                _, gw, ge = l.split()[:3]
                send(f"⛽ {sym} · WALLET GOT GAS\n👛 {gw[:6]}…{gw[-4:]} just received {ge} ETH\nIt holds a big {sym} bag and couldn't move it before. A transfer or exchange deposit may follow.\n💲 Now {live}\n🔗 https://etherscan.io/address/{gw}"); continue
            if l.startswith("WHALE "):
                parts = l.split(); _, kind, w, amt, left, usd, tot = parts[:7]
                chg, fr, st0 = (parts[7:10] + ["na", "na", "0"])[:3]
                sell = kind == "SELL"; st0 = float(st0)
                if sym == "BTW" and sell: btw_float_event("WHALE", usd)
                pct = float(left) / st0 * 100 if st0 > 0 else None
                top = f"{'🔴 SOLD' if sell else ('🟢 RECEIVED' if sym == 'STRK' else '🟢 BOUGHT')} {fmt(amt)} ${sym} · ~${float(usd):,.0f}"
                if pct is not None: top += f"\n{bar(pct)} {pct:.0f}% of their starting {sym} left"
                whale.append(top + "\n\n" + card(f"🐋 {sym} · WHALE {kind} {'🔴' if sell else '🟢'}", f"{w[:6]}…{w[-4:]}",
                          [("💰 Moved", f"{fmt(amt)} {sym} (~${float(usd):,.0f})"), ("👛 Left", fmt(left) + (f" ({pct:.0f}% of start)" if pct is not None else "")),
                           *([("📦 15 wallets", f"{float(tot)/1e9:.2f}B ({float(tot)/1e9:.1f}% supply)")] if sym == "AKE" else []), ("💲 Now", live),
                           ("📈 24h", f"{chg}%"), ("💸 Funding", f"{fr}%" + (" 🔥 crowded shorts" if fr != "na" and float(fr) < -0.1 else ""))],
                          risk=("🔓 A JCT unlock wallet moved: vesting has started. Watch for exchange deposits." if sym == "JCT" else "More supply can hit the market. Watch the short setups.") if sell else ("Wallet refilled: it sent 30M to Bybit on Nov 4, so another deposit may follow." if sym == "STRK" else ""),
                          tail=f"🔗 https://{'etherscan.io' if sym in ('STRK', 'JCT', 'H') else 'bscscan.com'}/address/{w}"))
                continue
            m = re.match(r"(ALERT [A-Z ]+|MOMENTUM|INVALID):\s*(.*)", l)
            if not m: continue
            ev, body = m.group(1), m.group(2)
            # 2026-11-05: autolv shorts OFF (90d backtest: shorts lost in every variant; longs +$18, positive both halves).
            # Shorts now come only from the gainers scanner. Short-side heads-ups/resets/momentum are muted too.
            if ev != "ALERT LONG DIP" and "fix" not in script: print("autolv short off", sym, ev); continue
            if ev in ("ALERT REJECTION", "ALERT RETEST FAILED", "ALERT SETUP A", "ALERT SETUP B", "ALERT BREAKDOWN", "ALERT SETUP SHORT"):
                name = {"ALERT REJECTION": "Auto, rejected at 4h high", "ALERT SETUP A": "Setup A, top failed", "ALERT SETUP SHORT": "Fixed setup, short",
                        "ALERT SETUP B": "Setup B, blow-off rejected", "ALERT RETEST FAILED": "Setup B, failed retest", "ALERT BREAKDOWN": "Setup B, 1h breakdown"}[ev]
                if sym in ("Q", "AIN", "STRK") and ev in ("ALERT REJECTION", "ALERT SETUP A") and not allow(sym + ev, 2 if sym == "Q" else 3): continue
                cand, plan = (body.split(" Short plan: ") + [""])[:2]
                mn = re.match(r"\[(.+?)\]\s*", cand)
                if mn: name = mn.group(1); cand = cand[mn.end():]
                e0 = num(r"entry", plan); late = ""
                mul = script in MULTI
                if any(t["sym"] == sym and t.get("side", "SHORT") == "SHORT" and (not mul or t["label"] == name) for t in trades): print("dup signal, open short", sym); continue
                flip_close(sym, "SHORT", live, name)
                try:
                    if e0 and float(live) < e0 * 0.98: late = " Price is already below entry, so wait for a bounce toward entry rather than chasing."
                except Exception: pass
                why = re.sub(r"\s*(Mon|Tue|Wed|Thu|Fri|Sat|Sun) \d\d:\d\d-\d\d:\d\d WAT", "", cand).strip().rstrip(".")
                send(card(f"🔴 SHORT · {sym}", f"📌 {name}",
                          [("🚪 Entry", raw(r"entry", plan)), ("🛑 Stop", raw(r"SL(?: above)?", plan)),
                           ("🎯 TP1", raw(r"TP1", plan)), ("🎯 TP2", raw(r"TP2", plan)), ("💲 Now", live)],
                          why, NOTE.get(sym, "") + (" Price is below entry, wait for a bounce. Don't chase." if late else ""),
                          "🔔 I'll ping you at TP or stop."))
                track(sym, name, plan.replace("SL above", "SL"), multi=script in MULTI)
            elif ev in ("ALERT LONG DIP", "ALERT SETUP LONG"):
                name = "Auto, bounced off 4h low" if ev == "ALERT LONG DIP" else "Fixed setup, long"
                if ev == "ALERT LONG DIP" and not allow(sym + ev, 2): continue
                cand, plan = (body.split(" Long plan: ") + [""])[:2]
                e0 = num(r"entry", plan); late = False
                if any(t["sym"] == sym and t.get("side") == "LONG" for t in trades): print("dup long, open long", sym); continue
                flip_close(sym, "LONG", live, name)
                try: late = bool(e0 and float(live) > e0 * 1.02)
                except Exception: pass
                why = re.sub(r"\s*(Mon|Tue|Wed|Thu|Fri|Sat|Sun) \d\d:\d\d-\d\d:\d\d WAT", "", cand).strip().rstrip(".")
                send(card(f"🟢 LONG · {sym}", f"📌 {name}",
                          [("🚪 Entry", raw(r"entry", plan)), ("🛑 Stop", raw(r"SL(?: below)?", plan)),
                           ("🎯 TP1", raw(r"TP1", plan)), ("🎯 TP2", raw(r"TP2", plan)), ("💲 Now", live)],
                          why, NOTE.get(sym, "") + (" Price already bounced above entry, wait for a dip. Don't chase." if late else ""),
                          "🔔 I'll ping you at TP or stop."))
                track(sym, name, plan.replace("SL below", "SL"), "LONG")
            elif ev == "ALERT BREAK":
                send(f"⚠️ {sym} · HEADS-UP\nNot an entry yet\n{LINE}\n📊 {body}\n💲 Now {live}")
            elif ev == "MOMENTUM":
                if allow(sym + "MOM", 6): send(f"🟢 {sym} · MOMENTUM UP\n⛔ Shorts invalid, stay out\n{LINE}\n📊 {body}\n💲 Now {live}")
            elif ev == "INVALID":
                send(f"↩️ {sym} · SETUP B RESET\n{LINE}\n📊 {body}\n💲 Now {live}")

        for m_ in whale: send(m_)

setups()

# ---- BTC & ETH trend-breakout signals (long and short) ----
def handle_signals(out):
  for l in out.splitlines():
      m = re.match(r"SIGNAL (\w+) (LONG|SHORT) close (\S+) level (\S+) at (\S+) (.*) risk (\S+)", l)
      if not m: continue
      sym, side, cl, lvl, hhmm, plan, risk = m.groups()
      if any(t["sym"] == sym and t.get("side", "SHORT") == side for t in trades): print("skip, open trade same side", sym); continue
      up = side == "LONG"
      flip_close(sym, side, cl, "breakout" if " rsi" not in l else "RSI snap-back")
      rk = re.search(r"kind rsi(\d*) (\d+)", l); m15 = bool(rk and rk.group(1))
      why = (f"1h close {cl} broke above the 24h high {lvl}, trend up" if up else f"1h close {cl} broke below the 24h low {lvl}, trend down")
      if rk: why = (f"{'15m ' if m15 else '1h '}RSI {rk.group(2)}: oversold dip inside an uptrend, snap-back long" if up else f"{'15m ' if m15 else '1h '}RSI {rk.group(2)}: overbought pop inside a downtrend, snap-back short")
      p = dict(re.findall(r"(entry|SL|TP1|TP2) (\S+)", plan))
      send(card(f"{'🟢 LONG' if up else '🔴 SHORT'} · {sym}", (f"📌 {'15m' if m15 else '1h'} RSI snap-back · {hhmm} WAT" if rk else f"📌 24h {'breakout' if up else 'breakdown'} · {hhmm} WAT"),
                [("🚪 Entry", p['entry']), ("🛑 Stop", f"{p['SL']} ({risk}%)"), ("🎯 TP1", p['TP1']), ("🎯 TP2", p['TP2'])],
                why, ("Backtest 71% hit TP1 first (~14/month). Close most at TP1; stop is 1.5x TP1." if m15 else "Backtest 72% hit TP1 first. Close most at TP1; the stop is 2x wider than TP1." if rk else "NVDA backtest ~50% hit TP1 first, about breakeven: use your levels." if sym == "NVIDIA" else "Backtest ~54% hit TP1 first."),
                "🔔 I'll ping you at TP or stop."))
      track(sym, f"{side.lower()} {'rsi snap-back' if rk else 'breakout'}", plan, side)

# ---- NVDA post-close reversal (once per weekday, 16:00-16:30 New York time) ----
def handle_closerev(out):
  for l in out.splitlines():
      if l.startswith("NOTICE "): send(l[7:]); continue   # skip-day notice (e.g. earnings night), no trade card
      if not l.startswith("CLOSEREV"): continue
      f = l.split(); side = f[1]; up = side == "LONG"
      p = dict(zip(f[2::2], f[3::2]))
      if any(t["sym"] == "NVIDIA" and t["label"] == "post-close reversal" for t in trades): continue
      send(card(f"{'🟢 LONG' if up else '🔴 SHORT'} · NVDA", f"📌 Post-close reversal · exit {p['exit']} WAT",
                [("📊 Last hour", f"{p['move']}% ({p['c15']} → {p['c16']})"), ("🚪 Entry", p['entry']), ("🛑 Stop", f"{p['SL']} (1%)"),
                 ("🎯 TP1", f"{p['TP1']} (1%)"), ("🎯 TP2", f"{p['TP2']} (1.5%)"), ("⏰ Exit", f"{p['exit']} WAT if no TP or stop")],
                f"NVDA {'fell' if up else 'rose'} {p['move'].lstrip('+-')}% in the last hour before the US close; after the close it usually snaps back.",
                "Futures only (MEXC event bets are closed now). Backtest 67% win over 11 months, avg +0.11% a trade before leverage.",
                "🔔 I'll ping you at TP, stop, or the 1-hour exit."))
      track("NVIDIA", "post-close reversal", f"entry {p['entry']} SL {p['SL']} TP1 {p['TP1']} TP2 {p['TP2']}", side)
      for t in trades:
          if t["sym"] == "NVIDIA" and t["label"] == "post-close reversal": t["exp"] = int(p["exp"])

# ---- RSI snap-back event-bet calls, BTC + ETH (user 2026-11-30: send every call, mark late ones with minutes late) ----
def handle_rsi5():
  for l in run(["python3", "scripts/rsi5.py"], 60, 1).splitlines():
      if l.startswith("RSI5 "):
          try: send(json.loads(l[5:]))
          except Exception as e: print("rsi5", e)

handle_rsi5()
handle_closerev(run(["python3", "scripts/nvdaclose.py"], 60, 1))
print(run(["python3", "scripts/desk.py"], 420, 1)[-1500:])  # 2026-12-02: Cumberland ARIA desk + Galaxy EVAA wallet exchange-deposit watch (self-sends)
handle_signals(run(["python3", "scripts/majors.py"]))
handle_signals(run(["python3", "scripts/nvda15.py"]))

# ---- gainers short watcher ----
for l in run(["python3", "scripts/gainers.py"]).splitlines():
    if not (l.startswith("ALERT ") or l.startswith("ALERT2 ")): continue
    lh = l.startswith("ALERT2")
    try:
        sym = l.split()[1].replace("_USDT", "")
        if any(t["sym"] == sym and t.get("side", "SHORT") == "SHORT" for t in trades): print("skip gainer, open short", sym); continue   # 2026-11-07: no stacking a 2nd/3rd short on a coin while one is still open (EVAA x3)
        g = lambda k: re.search(r"(?:^|[ |])" + k + r" ?([\-0-9.e+]+)", l).group(1)
        t = re.search(r"1h (\d\d:\d\d) WAT", l).group(1)
        ch = float(re.search(r"24h \+?(-?[0-9.]+)%", l).group(1))
        fund = float(g("funding")) * 100; live = g("live"); tp1 = float(g("tp1"))
        entry = re.search(r"entry ([0-9.e\-]+-[0-9.e\-]+)", l).group(1)
        warn = " Funding very negative: squeeze risk." if fund < -0.1 else ""
        played = float(live) <= tp1
        why = (f"Lower-high bounce failed under 24h high {g('high')}, closed {g('c')}. Riskier, trend can resume" if lh else
               f"Tagged 24h high {g('high')} and closed red at {g('c')}")
        send(card(f"🔴 SHORT{' (fade)' if lh else ''} · {sym}", f"📌 {ch:+.1f}% in 24h · {t} WAT" + ("\n⚠️ HIGH RISK: fading a coin that's still pumping. Stops hit more often." if lh else ""),
                  [("🚪 Entry", entry), ("🛑 Stop", g('stop')), ("🎯 TP1", g('tp1')), ("🎯 TP2", g('tp2')),
                   ("💲 Now", live), ("💸 Funding", f"{fund:+.3f}%")],
                  why, "Wicks 20%+." + warn,
                  "⛔ Already past TP1, don't chase." if played else "🔔 I'll ping you at TP or stop."))
        if not played: flip_close(sym, "SHORT", live, "gainer short"); track(sym, "fade short" if lh else "top short", f"entry {entry.split('-')[0]} SL {g('stop')} TP1 {g('tp1')} TP2 {g('tp2')}")
    except Exception as e:
        print("gainer parse", e, l)


# ---- Upbit KRW listing notices (2026-12-29, user request) ----
def handle_upbit():
    for l in run(["python3", "scripts/upbit.py"], 40, 1).splitlines():
        if not l.startswith("UPBIT\t"): continue
        try:
            _, syms, pid, title, link, px = l.split("\t", 5)
            send(f"🇰🇷 UPBIT KRW LISTING · {syms}\n{LINE}\n{title}\n💲 MEXC perp now: {px}\n🔗 {link or 'https://t.me/NewListingsFeed/' + pid}\n{LINE}\n"
                 "Long plan (backtested): don't buy the first candle. Wait for a 25-30% drop from the post-news top, "
                 "buy there, stop 5% below entry, sell half at +20% and move stop to entry, close the rest the same day.\n"
                 "Short fade: backtest was break-even, so skip it or go tiny at 2x.\nNot advice. Fast wicks slip stops.")
        except Exception as e: print("upbit", e, l)

handle_upbit()

# ---- breaking news (Watcher Guru feed, 2026-11-07) ----
NEWSICON = {"NVDA": "🟩", "BTC/ETH": "🟠", "EXCHANGE": "🏦", "COINS": "🪙", "MACRO": "🏛"}
for l in run(["python3", "scripts/news.py"], 60, 1).splitlines():
    if not l.startswith("NEWS "): continue
    try:
        head, pid, txt = l.split("\t", 2); tag = head[5:]
        send(f"📰 NEWS · {tag} {NEWSICON.get(tag, '')}\n{LINE}\n{txt}\n🔗 {pid if pid.startswith('http') else 'https://t.me/' + pid}\nHeadline only, not a signal. Watch the next 5–15m candle before acting.")
    except Exception as e: print("news", e, l)

# ---- on-chain whale alerts ----
moves = {}
for l in run(["node", "scripts/onchain.mjs"], 120, 1).splitlines():
    try: j = json.loads(l)
    except Exception: continue
    if "kind" not in j or j["kind"] in ("MINT", "BURN"): continue
    lbl = (j.get("from_label") or "") + (j.get("to_label") or "")
    if any(w in lbl.lower() for w in ("router", "pancake", "pool", "uniswap")) and (j.get("pct_mcap") or 0) < 2: continue
    k = (j["sym"], j["from"], j["to"])
    if k in moves: moves[k]["amount"] += j["amount"]; moves[k]["usd"] += j["usd"]; moves[k]["txs"].append(j["tx"])
    else: j["txs"] = [j["tx"]]; moves[k] = j
READ = {"COLD TO HOT": "Exchange housekeeping, not confirmed selling. It does stage inventory, so watch for follow-on moves.",
        "HOT TO COLD": "Exchange housekeeping; coins moving to storage.",
        "INTERNAL EXCHANGE": "Internal exchange shuffle, not confirmed selling.",
        "EXCHANGE DEPOSIT": "A private wallet sending to an exchange is possible sell pressure, not confirmed.",
        "EXCHANGE WITHDRAWAL": "Withdrawal to a private wallet is neutral to mildly bullish.",
        "EXCHANGE TO EXCHANGE": "Exchange-to-exchange move; often market-maker or rebalancing.",
        "WHALE TRANSFER": "Unlabeled to unlabeled, so the intent is unclear."}
sh = lambda a, lab: lab or (a[:6] + "…" + a[-4:])
for j in moves.values():
    mc = j.get("mcap") or 0; oi = j.get("oi_usd_mexc") or 0; f = (j.get("funding") or 0) * 100
    oip = oi / mc * 100 if mc else 0
    pos = ("Negative funding with OI above 50% of mcap means crowded shorts and squeeze risk." if f < 0 and oip > 50 else
           "Hot positive funding: longs are crowded, so dump risk is up." if f >= 0.1 else
           "Funding is mildly positive, so longs pay a little. OI isn't extreme." if f > 0 else
           "Funding is slightly negative. OI isn't extreme." if oip <= 50 else "OI is high relative to mcap.")
    pct_mcap = j.get("pct_mcap") or (j["usd"] / mc * 100 if mc else 0)
    pct_vol = j.get("pct_vol") or 0
    scan = "https://etherscan.io/tx/" if j["chain"] == "ethereum" else "https://bscscan.com/tx/"
    txl = "\n".join(scan + t for t in j["txs"][:3])
    tier = "🔴 MAJOR" if pct_mcap >= 5 else "🟠 LARGE" if pct_mcap >= 2 else "🔵 NOTABLE"
    icon = {"COLD TO HOT": "🔥", "HOT TO COLD": "🧊", "EXCHANGE DEPOSIT": "📥", "EXCHANGE WITHDRAWAL": "📤"}.get(j["kind"], "🐋")
    chain = "Ethereum" if j["chain"] == "ethereum" else "BNB Chain"
    if j["sym"] == "BTW" and j["kind"] == "EXCHANGE DEPOSIT": btw_float_event("DEPOSIT", j["usd"])
    send(card(f"{icon} {j['sym']} · {j['kind']}", f"{tier} · {chain}",
              [("💰 Size", f"${j['usd']:,.0f} ({fmt(j['amount'])})"), ("➡️ Route", f"{sh(j['from'], j.get('from_label'))} → {sh(j['to'], j.get('to_label'))}"),
               ("📊 Mcap", f"{pct_mcap:.2f}% of ${mc/1e6:.1f}M"), ("📈 24h", f"{j.get('chg24', 0):+.2f}%"),
               ("💸 Funding", f"{f:+.4f}%"), ("📂 OI", f"{oip:.0f}% of mcap")],
              READ.get(j['kind'], ''), pos, "🔗 " + txl))

check_btw_float()
json.dump(rl, open(RL, "w"))
json.dump(trades, open(TR, "w"))

# ---- fast tracker loop: GitHub cron fires about hourly, so keep checking stops/TPs every minute ----
if not DRY:
    end = time.time() + 50 * 60
    last_setup = time.time()
    last_major = time.time()
    hard = time.time() + 70 * 60   # job timeout is 75 min
    while time.time() < end or any(t.get("exp") and t["exp"] + 120 > time.time() for t in trades) and time.time() < hard:
        time.sleep(60)
        handle_signals(run(["python3", "scripts/nvda15.py"], 60, 1))
        handle_rsi5()
        handle_upbit()
        # 2026-11-11 (user): 1h breakout signals arrived ~45 min late because majors.py only ran at job start. Now checked right after each 1h close.
        if time.time() // 3600 != last_major // 3600 and time.time() % 3600 > 45:
            last_major = time.time()
            try: handle_signals(run(["python3", "scripts/majors.py"], 60, 1))
            except Exception as e: print("majors err", e)
        handle_closerev(run(["python3", "scripts/nvdaclose.py"], 60, 1))
        if time.time() // 900 != last_setup // 900 and time.time() % 900 > 45:  # once per 15m candle, just after it closes
            last_setup = time.time()
            try: setups()
            except Exception as e: print("setups err", e)
            check_btw_float()
        check_trades()
        json.dump(trades, open(TR, "w"))
print("done")

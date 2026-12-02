# Desk/whale exchange-deposit watch, added 2026-12-02 ~10:00 WAT (user said yes).
# Source: Nox Flow posts 3206-3208 (Dec 2). Only address prefixes were public:
#  - Cumberland DRW desk: pulls ARIA off Gate hot, sends back to Gate deposit 0x4cc3... (pattern before Q/EVAA/BTW/PIEVERSE dumps).
#    Pulled ~3.0M ARIA a few hours before 07:36 WAT Dec 2; holds ~9.2M.
#  - Galaxy-funded EVAA wallet 0xcd89...: got 329.9K EVAA Nov 13 (with ~30 other tokens) from Galaxy 0x0253...; sent 50K to Gate deposit 0x81d... before 07:56 WAT Dec 2.
# Step 1 (once): find full addresses from on-chain logs, report them plus the tokens 0xcd89 got on Nov 13.
# Step 2 (every run): alert when the desk's ARIA or the Galaxy wallet's EVAA balance drops (sent out), noting if it went to the Gate deposit.
import json, os, time, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}
RPCS = ["https://bsc-rpc.publicnode.com", "https://bsc-dataseed.bnbchain.org", "https://bsc-mainnet.public.blastapi.io", "https://bsc-dataseed1.defibit.io"]
TF = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
ARIA = "0x5d3a12c42e5372b2cc3264ab3cdcf660a1555238"
EVAA = "0xaa036928c9c0df07d525b55ea8ee690bb5a628c1"
ST = "state/desk.json"
TOKEN = os.environ.get("TG_TOKEN", ""); CHAT = "6335292530"
s = json.load(open(ST)) if os.path.exists(ST) else {}
_k = [0]

def rpc(m, p):
    for _ in range(10):
        r = RPCS[_k[0] % len(RPCS)]
        try:
            x = json.load(urllib.request.urlopen(urllib.request.Request(r, json.dumps({"jsonrpc": "2.0", "id": 1, "method": m, "params": p}).encode(), UA), timeout=25))
            if "result" in x: return x["result"]
            if m == "eth_getLogs": return x  # let caller shrink range
        except Exception:
            pass
        _k[0] += 1; time.sleep(0.6)
    return None

def send(t):
    print(t)
    if not TOKEN: return
    try: urllib.request.urlopen(f"https://api.telegram.org/bot{TOKEN}/sendMessage", urllib.parse.urlencode({"chat_id": CHAT, "text": t, "disable_web_page_preview": "true"}).encode(), timeout=20)
    except Exception as e: print("send fail", e)

def bts(n): return int(rpc("eth_getBlockByNumber", [hex(n), False])["timestamp"], 16)

def block_at(ts):
    hi = int(rpc("eth_blockNumber", []), 16); lo = hi - 8_000_000
    while hi - lo > 50:
        mid = (lo + hi) // 2
        if bts(mid) < ts: lo = mid
        else: hi = mid
    return lo

def logs(addr, a, b, topics):
    out, step, x = [], 3000, a
    while x <= b:
        e = min(x + step - 1, b)
        q = {"fromBlock": hex(x), "toBlock": hex(e), "topics": topics}
        if addr: q["address"] = addr
        r = rpc("eth_getLogs", [q])
        if isinstance(r, list): out += r; x = e + 1; time.sleep(0.25)
        elif step > 200: step //= 2
        else: x = e + 1  # give up on this slice
    return out

def a(t): return "0x" + t[26:]
def call(to, data):
    r = rpc("eth_call", [{"to": to, "data": data}, "latest"]); return r
def dec(tok):
    r = call(tok, "0x313ce567"); return int(r, 16) if r and r != "0x" else 18
def sym(tok):
    r = call(tok, "0x95d89b41")
    try:
        b = bytes.fromhex(r[2:]); n = int.from_bytes(b[32:64], "big"); return b[64:64 + n].decode(errors="ignore") or "?"
    except Exception: return "?"
def bal(tok, w):
    r = call(tok, "0x70a08231" + w[2:].rjust(64, "0")); return int(r, 16) / 10 ** dec(tok) if r else None

def T(iso): return int(time.mktime(time.strptime(iso, "%Y-%m-%d %H:%M")))  # UTC on runner

if not s.get("found"):
    # Galaxy wallet: EVAA 0xcd89.. -> 0x81d.. ~50K, Dec 1 22:00 - Dec 2 07:00 UTC
    b0, b1 = block_at(T("2026-12-01 22:00")), block_at(T("2026-12-02 07:00"))
    for l in logs(EVAA, b0, b1, [TF]):
        f, t = a(l["topics"][1]), a(l["topics"][2]); v = int(l["data"], 16) / 1e18
        if f.startswith("0xcd89") and t.startswith("0x81d") and v > 30000:
            s["galaxy"], s["galaxy_dep"] = f, t
        if f.startswith("0xcd89"): s.setdefault("galaxy", f)
    # Desk: ~3M ARIA in, Dec 1 20:00 - Dec 2 06:40 UTC; also any ARIA ever sent to 0x4cc3..
    b0, b1 = block_at(T("2026-12-01 20:00")), block_at(T("2026-12-02 06:40"))
    big = []
    for l in logs(ARIA, b0, b1, [TF]):
        v = int(l["data"], 16) / 1e18
        if 2.5e6 <= v <= 3.5e6: big.append((a(l["topics"][1]), a(l["topics"][2]), v))
    cand = {}
    for f, t, v in big:
        b = bal(ARIA, t) or 0
        if 7e6 <= b <= 12e6: cand[t] = b
    if cand: s["desk"] = max(cand, key=cand.get)
    s["big_aria"] = big[:10]
    rep = ["🔎 Desk watch: addresses found (BNB Chain)",
           f"Galaxy EVAA wallet: {s.get('galaxy', 'not found')}",
           f"Its Gate deposit: {s.get('galaxy_dep', 'not found')}",
           f"Cumberland ARIA desk: {s.get('desk', 'not found')}"]
    # Tokens the Galaxy wallet received on Nov 13 (UTC)
    g = s.get("galaxy")
    if g:
        b0, b1 = block_at(T("2026-11-13 00:00")), block_at(T("2026-11-14 00:00"))
        got = {}
        for l in logs(None, b0, b1, [TF, None, "0x" + g[2:].rjust(64, "0")]):
            tok = l["address"].lower(); got[tok] = got.get(tok, 0) + int(l["data"], 16)
        toks = []
        for tok, raw in got.items():
            d = dec(tok); toks.append((sym(tok), tok, raw / 10 ** d, bal(tok, g)))
        s["nov13"] = toks
        rep.append(f"Tokens it got Nov 13: {len(toks)}")
        rep += [f"{x[0]}: got {x[2]:,.0f}, holds {x[3] or 0:,.0f}" for x in sorted(toks)[:40]]
    s["found"] = bool(s.get("galaxy") or s.get("desk")); s["tries"] = s.get("tries", 0) + 1
    if s["found"] or s["tries"] >= 3: send("\n".join(rep)); s["found"] = True

# Every run: balance drops
W = [("desk", ARIA, "ARIA", 300000, "Cumberland desk", "0x4cc3"), ("galaxy", EVAA, "EVAA", 10000, "Galaxy-funded wallet", "0x81d")]
for key, tok, name, MIN, who, dep in W:
    w = s.get(key)
    if not w: continue
    b = bal(tok, w)
    if b is None: continue
    old = s.get(key + "_bal"); s[key + "_bal"] = b
    if old is not None and old - b >= MIN:
        try: px = float(json.load(urllib.request.urlopen(urllib.request.Request(f"https://contract.mexc.com/api/v1/contract/ticker?symbol={name}_USDT", headers={"User-Agent": "Mozilla/5.0"}), timeout=15))["data"]["lastPrice"])
        except Exception: px = 0
        n = old - b
        send(f"🚨 {who} sent out {n:,.0f} {name} (~${n * px:,.0f}). Still holds {b:,.0f}.\n"
             f"Pattern says a send to Gate deposit {dep}… came before the dump. Check where it went: https://bscscan.com/address/{w}#tokentxns\nNot a trade signal on its own.")
json.dump(s, open(ST, "w"))

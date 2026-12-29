# Upbit listing alerts (2026-12-29, user request): KRW, BTC and USDT markets (widened 2026-12-29 after MAGMA). Checked every minute.
# Upbit's API blocks GitHub runners (403), so this reads the public New Listings Feed channel.
# Prints: UPBIT\t<SYM,SYM>\t<post id>\t<title>\t<upbit link>\t<mexc prices>
import html, json, os, re, urllib.request
ST = "state/upbit.json"
st = json.load(open(ST)) if os.path.exists(ST) else {}
try:
    s = urllib.request.urlopen(urllib.request.Request("https://t.me/s/NewListingsFeed", headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read().decode("utf-8", "ignore")
except Exception as e:
    print("nlf fetch fail", e); raise SystemExit
posts = re.findall(r'data-post="NewListingsFeed/(\d+)".*?<div class="tgme_widget_message_text[^>]*>(.*?)</div>', s, re.S)
last = st.get("last"); out = []
for pid, raw in posts:
    pid = int(pid)
    if last is None or pid <= last: continue          # first run seeds silently
    t = html.unescape(re.sub(r"<[^>]+>", "", raw)).replace("・", "").strip()
    if not re.search(r"\bUpbit\b", t): continue
    mk = "KRW" if re.search(r"\bKRW\b", t) else "BTC/USDT"   # feed tags KRW; untagged posts are BTC/USDT markets
    link = next((l for l in re.findall(r'href="([^"]+)"', raw) if "upbit.com" in l), "")
    syms = re.findall(r"\$([A-Z0-9]{2,12})", t)
    px = []
    for sy in syms:
        try:
            q = json.load(urllib.request.urlopen(f"https://contract.mexc.com/api/v1/contract/ticker?symbol={sy}_USDT", timeout=10))
            px.append(f"{sy} {q['data']['lastPrice']}" if q.get("success") else f"{sy} no MEXC perp")
        except Exception: px.append(f"{sy} ?")
    out.append(f"UPBIT\t{','.join(syms)}\t{pid}\t[{mk} market] {t[:180]}\t{html.unescape(link)}\t{' · '.join(px) or '-'}")
if posts:
    st["last"] = max([int(p) for p, _ in posts] + [last or 0]); json.dump(st, open(ST, "w"))
print("\n".join(out))

# Upbit KRW listing notices (2026-12-29, user request). Checked every minute.
# Prints: UPBIT\t<SYM,SYM>\t<notice id>\t<KST time>\t<title>\t<mexc price or ->
import json, os, re, urllib.request
ST = "state/upbit.json"
st = json.load(open(ST)) if os.path.exists(ST) else {}
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
     "Accept": "application/json", "Origin": "https://upbit.com", "Referer": "https://upbit.com/"}
URLS = ["https://api-manager.upbit.com/api/v1/announcements?os=web&page=1&per_page=20&category=trade",
        "https://api-manager.upbit.com/api/v1/notices?page=1&per_page=20&thread_name=general"]
notes = None
for u in URLS:
    try:
        j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=15))
        d = j.get("data") or {}
        notes = d.get("notices") or d.get("list") or []
        if notes: break
    except Exception as e:
        print("upbit fetch fail", u[:60], str(e)[:80])
if notes:
    last = st.get("last")
    out = []
    for n in sorted(notes, key=lambda x: x.get("id", 0)):
        nid = n.get("id", 0); t = n.get("title", "")
        if last is None or nid <= last: continue
        krw = re.search(r"KRW", t) or "원화" in t
        listing = re.search(r"market support|디지털 자산 추가|거래 지원 안내|신규 거래지원", t, re.I)
        if not (krw and listing) or re.search(r"update|변경|연기", t, re.I) and nid in st.get("sent", []): continue
        syms = re.findall(r"\(([A-Z0-9]{2,12})\)", t)
        px = []
        for s in syms:
            try:
                q = json.load(urllib.request.urlopen(f"https://contract.mexc.com/api/v1/contract/ticker?symbol={s}_USDT", timeout=10))
                px.append(f"{s} {q['data']['lastPrice']}" if q.get("success") else f"{s} no MEXC perp")
            except Exception: px.append(f"{s} ?")
        out.append(f"UPBIT\t{','.join(syms)}\t{nid}\t{(n.get('first_listed_at') or n.get('listed_at') or '')[:16].replace('T',' ')}\t{t[:200]}\t{' · '.join(px) or '-'}")
        st.setdefault("sent", []).append(nid)
    st["last"] = max([n.get("id", 0) for n in notes] + [last or 0])
    st["sent"] = st.get("sent", [])[-50:]
    st["ok"] = True
    json.dump(st, open(ST, "w"))
    print("\n".join(out))

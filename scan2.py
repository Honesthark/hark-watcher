# One-off (2026-12-02): tokens the Galaxy-funded wallet received Nov 12-14 UTC, and how each ran since (MEXC perp daily).
import json,time,urllib.request,sys
sys.argv=["x"]; exec(open("scripts/desk.py").read().split("if not s.get(\"found\")")[0])
G="0xcd89bdcc2e64dcbc0a3c5ac9a85a8c611dd3e7c3"
b0,b1=block_at(T("2026-11-12 12:00")),block_at(T("2026-11-14 12:00"))
print("blocks",b0,b1)
got={};x=b0;step=1500;fails=0
while x<=b1:
    e=min(x+step-1,b1)
    r=rpc("eth_getLogs",[{"fromBlock":hex(x),"toBlock":hex(e),"topics":[TF,None,"0x"+G[2:].rjust(64,"0")]}])
    if isinstance(r,list):
        for l in r:
            t=l["address"].lower(); got.setdefault(t,[0,a(l["topics"][1]),int(l["blockNumber"],16)]); got[t][0]+=int(l["data"],16)
        x=e+1; time.sleep(0.2)
    elif step>150: step//=2
    else: fails+=1; x=e+1
print("tokens",len(got),"failed slices",fails)
def kl(sym):
    try:
        d=json.load(urllib.request.urlopen(urllib.request.Request(f"https://contract.mexc.com/api/v1/contract/kline/{sym}_USDT?interval=Day1&start={T('2026-11-13 00:00')}&end={int(time.time())}",headers={"User-Agent":"Mozilla/5.0"}),timeout=15))["data"]
        return d["open"][0],max(d["high"]),d["close"][-1]
    except Exception: return None
for t,(raw,frm,bn) in got.items():
    sy=sym(t);dc=dec(t);k=kl(sy.upper())
    run=f"open {k[0]:.6g} peak {k[1]:.6g} ({k[1]/k[0]:.1f}x) now {k[2]:.6g} ({k[2]/k[0]:.2f}x)" if k and k[0] else "no MEXC perp"
    print(f"TOK {sy} {t} got {raw/10**dc:,.0f} from {frm[:8]} holds {bal(t,G) or 0:,.0f} | {run}")

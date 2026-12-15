from epoch356 import pd,json,Path,write,daily
import urllib.request,sys
def get(k):
    p=Path(f".local/anchor356-{k}.json")
    if not p.exists() and "--fetch" in sys.argv:
        try:
            u=f"https://blockchain.info/block-height/{k}?format=json"
            b=urllib.request.urlopen(u,timeout=28).read(18000000)
            info=[{j:i[j] for j in ("height","hash","time")} for i in json.loads(b)["blocks"] if i["main_chain"]]
        except Exception:
            u=f"https://blockstream.info/api/block-height/{k}"
            h=urllib.request.urlopen(u,timeout=15).read().decode().strip()
            assert len(h)==64
            t=json.load(urllib.request.urlopen("https://blockstream.info/api/block/"+h,timeout=15))
            info=[dict(height=t["height"],hash=t["id"],time=t["timestamp"])]
        assert len(info)==1 and info[0]["height"]==k
        p.write_text(json.dumps(info))
    return json.loads(p.read_bytes())[0]
if __name__=="__main__":
    h,_,_=daily()
    rows=[]
    for k in [210000,420000,630000,840000]:
        x=get(k)
        t=pd.Timestamp(x["time"],unit="s")
        d=h.index[h.searchsorted(k)]
        rows.append(dict(height=k,block_hash=x["hash"],utc=t,cumulative_day=d.date(),days=(t.normalize()-d).days))
    a=pd.DataFrame(rows)
    print(a.drop(columns="block_hash"))
    write(a,"r356/anchors.csv")

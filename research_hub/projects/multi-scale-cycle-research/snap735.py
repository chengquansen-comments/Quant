"""2026Q4 incomplete edition, observation through Q3. No forward score."""
import urllib.request,hashlib
from vintages732 import series,label,file,root,annual,quarterly_m2,load,pd,Path,out,put,read
def snapshot(download=False):
    q=pd.Period("2026Q4")
    a,b=load()
    frames=dict(G=a[q],P=b[q],M2=quarterly_m2()[q])
    index={}
    for k in series:
        name=root/(k+"_20261215.csv")
        u="https://alfred.stlouisfed.org/graph/alfredgraph.csv?id="+k+"&vintage_date=2026-12-15&cosd=2024-10-01&coed=2026-12-15"
        if download and not name.exists():
            raw=urllib.request.urlopen(u,timeout=40).read()
            assert raw.startswith(("observation_date,"+k+"_20261215").encode())
            name.write_bytes(raw)
        index[k]=dict(url=u,sha256=hashlib.sha256(name.read_bytes()).hexdigest())
        y=pd.read_csv(name,index_col=0,parse_dates=[0])
        assert list(y)==[k+"_20261215"]
        y.index=y.index.to_period("Q")
        assert y.index.equals(pd.period_range("2024Q4","2026Q3",freq="Q"))
        frames[label[k]]=y.iloc[:,0]/1000
    p=Path("r735/december.json")
    if download and not p.exists():put(p,index)
    assert read(p)==index
    rows=[]
    for k,s in frames.items():
        t=q-1
        v=annual(s,t,k);w=annual(s,t-1,k)
        rows.append(dict(k=k,version=q,end=t,prior=w,rate=v,move=v-w,status="partial_unscored"))
    out(pd.DataFrame(rows),"r735/preview.csv")
    previous=pd.read_csv("r735/common.csv").query("delay==1").set_index("key")
    d=[]
    for rec in rows:
        k=rec["k"]
        prior=previous.at[k,"credit"] if k in label.values() else previous.at["HH",k]
        change=rec["rate"]-prior
        revision=rec["prior"]-prior
        assert abs(change-revision-rec["move"])<1.e-10
        d.append(dict(k=k,prior=prior,recomputed=rec["prior"],now=rec["rate"],arrival=change,
             revision=revision,move=rec["move"],fraction=revision/change if abs(change)>1.e-8 else None))
    out(pd.DataFrame(d),"r735/bridge.csv")
if __name__=="__main__":snapshot()

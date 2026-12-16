"""Digest the generated paths and retain a compact complete error audit by target quarter."""
from turn422 import pd,np,out,Path,hashlib
import gzip
def run():
    root=Path(".local/gdpAssets")
    items=[];summaries=[]
    for name in ["paths"]+[k+"-"+s for k in ["target","vol"] for s in ["all","clean","pair","isolated"]]:
        p=root/(name+".csv.gz")
        data=gzip.decompress(p.read_bytes())
        items.append(dict(file=p.name,lines=data.count(b"\n")-1,bytes=p.stat().st_size,
                sha256=hashlib.sha256(p.read_bytes()).hexdigest(),table_sha256=hashlib.sha256(data).hexdigest()))
        if name not in ["target-all","vol-all"]:continue
        a=pd.read_csv(p)
        z=a[a.delay.eq(0)].copy()
        keys=["asset","h","measure","clock","quarter"]
        fields=["U","hold","S","C","Sx","Cx"]
        z[fields]=z[fields].sub(z.y,axis=0)**2
        q=z.groupby(keys)[fields].sum()
        q["n"]=z.groupby(keys).size()
        summaries.append(q.reset_index())
    out(pd.DataFrame(items),"r1401/cache.csv")
    out(pd.concat(summaries,ignore_index=True),"r1405/by_quarter.csv")
    print(items[0]["lines"],sum(a["lines"] for a in items[1:]))
if __name__=="__main__":run()

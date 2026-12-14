from finra214 import get,pd,json,Path,write
from short215 import align
from screen import np
def split(k):
    get(k)
    p=pd.DataFrame(json.loads(Path(".local/finra214-"+k+".json").read_bytes()))
    p["day"]=pd.to_datetime(p.tradeReportDate)
    def pivot(name):
        return p.pivot(index="day",columns="reportingFacilityCode",values=name).sort_index()
    total=pivot("totalParQuantity")
    return total.div(total.sum(axis=1),axis=0),pivot("shortParQuantity")/total
def run():
    z=align()
    w1,p1=split("SOXS")
    w2,p2=split("SOXL")
    def subset(a):
        b=a.loc[z.source].copy()
        b.index=z.index
        return b
    w1,p1,w2,p2=[subset(a) for a in [w1,p1,w2,p2]]
    assert w1.columns.equals(w2.columns)
    valid=(w1>0).all(axis=1)&(w2>0).all(axis=1)
    z=z[valid].copy()
    a=((w1+w2)*(p1-p2)/2).sum(axis=1)
    b=((p1+p2)*(w1-w2)/2).sum(axis=1)
    assert np.allclose((a+b)[valid],z.pair,rtol=0,atol=1e-12)
    components=dict(total=z.pair,rate=a[valid],composition=b[valid])
    shares=[]
    for key in w1.columns:
        def without(w,p):
            t=w.drop(columns=key)
            return (t*p.drop(columns=key)).sum(axis=1)/t.sum(axis=1)
        components["omit_"+key]=(without(w1,p1)-without(w2,p2))[valid]
        shares.append(dict(facility=key,SOXS_median=w1[key].median(),SOXL_median=w2[key].median(),
            SOXS_max=w1[key].max(),SOXL_max=w2[key].max()))
    rows=[]
    for label,g in [("all",z),*z.groupby("phase")]:
        for model in ["DG","BG"]:
            err=g.y-g[model]
            for key,s in components.items():
                x=s.loc[g.index]
                rows.append(dict(group=label,base=model,component=key,n=len(g),corr=x.corr(err),cov=x.cov(err),mean=x.mean()))
    a=pd.DataFrame(rows)
    print(pd.DataFrame(shares).to_string(index=False))
    print(a[(a.group=="all")&(a.base=="DG")].to_string(index=False))
    Path("r216").mkdir(exist_ok=True)
    write(pd.DataFrame(shares),"r216/weights.csv")
    write(a,"r216/components.csv")
if __name__=="__main__":
    run()

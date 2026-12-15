"""POST-RELEASE-SEGMENT 1.0. Fit far returns directly at the initial origin."""
from predict956 import read,fit,nonoverlap,pd,np,out,groups,Path
from effects959 import indices,key,variables
from windows953 import main,alt
import gzip
family={"daily":main,"calendar":[1]+alt}
previous={v:u for seq in family.values() for u,v in zip([0]+seq,seq)}
def windows():
    a=read()
    keys=groups[:-2]+["mode","period","origin"]
    outlist=[]
    for seq in family.values():
        z=a[a.h.isin(seq)].sort_values(keys+["h"]).copy()
        by=z.groupby(keys)
        z["left"]=by.h.shift(fill_value=0)
        z["start"]=by.end.shift().fillna(z.origin)
        z["segment"]=z.y-by.y.shift(fill_value=0.)
        assert z.left.eq(z.h.map(previous)).all() and (z.origin<=z.start).all() and (z.start<z.end).all()
        assert np.max(abs(z.groupby(keys).segment.cumsum()-z.y))<1e-8
        z["y"]=z.segment
        if seq!=main:z=z[z.h!=1]
        outlist.append(z)
    return pd.concat(outlist,ignore_index=True)
def fit_all():
    a=windows()
    rows=[];counts=[]
    for k,g in a.groupby(groups,sort=False):
        result=fit(g)
        counts.append(dict(zip(groups,k),left=previous[k[-2]],valid=len(g),predicted=0 if not result else len(result[0])))
        if result:
            for v in result[:2]:
                v["start"]=g.loc[v.index,"start"]
                rows.append(v)
    out(pd.DataFrame(counts),"r970/coverage.csv")
    d=pd.concat(rows,ignore_index=True)
    assert (d["last"]<d.origin).all() and d.start.notna().all()
    d["left"]=d.h.map(previous)
    out(d,".local/segment972.csv")
    for i,metric in enumerate(["return","direction"],971):
        x=d[(d["mode"]=="base")&(d.measure==metric)]
        y=pd.read_csv(f"r{i-17}/origins.csv.gz")
        m=x[x.h==1].merge(y[y.h==1],on=["event","asset","regime","period"],validate="one_to_one",suffixes=("","_prior"))
        assert len(m)==(y.h==1).sum()==(x.h==1).sum()
        assert max((m[k]-m[k+"_prior"]).abs().max() for k in ["truth"]+variables)<1.e-8
        path=Path(f"r{i}/origins.csv.gz")
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(gzip.compress(x.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
        print(i,len(x),len(m),flush=True)
def reduce(v):
    loss=v[variables].sub(v.truth,axis=0).pow(2).mean()
    return dict(n=len(v),S_gain=1-loss.Sx/loss.S,C_gain=1-loss.Cx/loss.C,
        separate=sum(nonoverlap(v)),targets=sum(nonoverlap(v.assign(origin=v.start))),**loss.to_dict())
def compare():
    a=pd.read_csv(".local/segment972.csv")
    for k in ["origin","start","end","last","mature"]:a[k]=pd.to_datetime(a[k],utc=True,format="mixed")
    late={k:g for k,g in a[a["mode"]=="delay"].groupby(key)}
    z=a[a["mode"]=="base"]
    summary=[];paired=[];gaps=[]
    prior=pd.read_csv(".local/path956.csv")
    hist={k:f.set_index("period") for k,f in prior[(prior["mode"]=="base")&(prior.measure!="risk")].groupby(key)}
    for (event,asset,regime,metric),g in z.groupby(["event","asset","regime","measure"]):
        labels=dict(event=event,asset=asset,regime=regime,measure=metric)
        for h,r in g.groupby("h"):
            k=(event,asset,regime,h,metric)
            assert r.period.is_unique and r.origin.is_monotonic_increasing
            info=indices(r,late.get(k))
            summary.append(dict(**labels,h=h,left=previous[h],targets=sum(nonoverlap(r.assign(origin=r.start))),**info))
        for name,seq in family.items():
            if name=="calendar" and not g.h.isin(alt).any():continue
            same=set(g.period)
            for h in seq:
                k=(event,asset,regime,h,metric)
                same&=set(g[g.h==h].period)
                same&=set(hist[k].index) if k in hist else set()
            gaps.append(dict(**labels,clock=name,shared=len(same)))
            if not same:continue
            for h in seq:
                k=(event,asset,regime,h,metric)
                r=g[(g.h==h)&g.period.isin(same)]
                old=hist[k].loc[r.period]
                assert len(r)==len(same) and (pd.to_datetime(old.origin,utc=True,format="mixed").values==r.origin.values).all()
                loss=old[variables].sub(old.truth,axis=0).pow(2).mean()
                paired.append(dict(**labels,clock=name,h=h,left=previous[h],cumulative_C=1-loss.Cx/loss.C,
                     cumulative_S=1-loss.Sx/loss.S,**reduce(r)))
    s=pd.DataFrame(summary);c=pd.DataFrame(paired)
    out(s,"r973/comparisons.csv")
    out(c,"r974/common.csv")
    out(pd.DataFrame(gaps),"r974/support.csv")
    out(s.groupby(["event","measure","outcome"]).size().rename("n").reset_index(),"r975/inventory.csv")
    v=c[(c.left>0)&(c.n>=60)].copy()
    v["cum"]=v.cumulative_C>0;v["seg"]=v.C_gain>0
    out(v.groupby(["clock","measure","h","cum","seg"]).size().rename("n").reset_index(),"r975/signs.csv")
    print(s.groupby(["measure","outcome"]).size())
    print(s[s.pass_screen][key+["n","S_gain","C_gain"]].to_string(index=False))
if __name__=="__main__":
    fit_all()
    compare()

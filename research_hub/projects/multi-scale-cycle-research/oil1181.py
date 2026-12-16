"""OIL-HIGH 1.0. Forecast future growth and prices using historical release editions."""
from macro1055 import pd,np,history,move,out
from turn422 import ridge,Path
from predict956 import nonoverlap
import gzip
terms=[1,3,6,12]
def inputs():
    x=pd.read_csv("r1177/inputs.csv")
    x.origin=pd.PeriodIndex(x.origin,freq="M")
    rows=[]
    for k,file in [("I","ipt"),("P","pcpi"),("K","pcpix")]:
        d=history(file)
        for t in sorted(x.origin.unique()):
            v=t-1;end=t-2
            control=move(d,v,end,3)
            old=move(d,v,end-3,3)
            for h in terms:
                edition=t+h+1
                ready=t+h+2
                label=move(d,edition,t+h,h) if ready<=pd.Period("2026-11") else np.nan
                rows.append(dict(asset=k,origin=t,known=end,recent=control,prior=old,edition=edition,mature=ready,
                      h=h,start=t+1,final=t+h,y=label,hold=move(d,v,end,h)))
    labels=pd.DataFrame(rows)
    out(labels,"r1179/labels.csv")
    return x.merge(labels,on="origin")
def forecast(a,k):
    small=["recent","prior","change1","change3","change12"]
    big=small+[j for j in ["I","P","M","C"] if k!=j]+["spread","slope","rms"]
    cols=big+["shock"]
    d=a.dropna(subset=cols+["hold","y"]).sort_values("origin")
    origin=d.origin.array.asi8
    n=np.searchsorted(d.mature.array.asi8,origin,side="left")
    positive=np.r_[0,d.shock.gt(0).cumsum()][n]
    at=np.flatnonzero((n>=60)&(positive>=5))
    y=d.y.to_numpy()
    v=d.iloc[at][["origin","asset","mode","window","h","mature","start","final","episode","rest","first",
                    "entry_unknown","change3","source","shock","y","hold"]].copy()
    v["n_train"]=n[at];v["past_active"]=positive[at]
    v["last"]=d.mature.iloc[n[at]-1].values
    assert (v["last"]<v.origin).all()
    v["U"]=[y[:n[i]].mean() for i in at]
    for name,f in [("S",small),("C",big),("Sx",small+["shock"]),("Cx",cols)]:
        X=d[f].to_numpy()
        z=[ridge(X[:n[i]],y[:n[i]],X[i]) for i in at]
        v[name]=z
    previous=-1;keep=[]
    for i in v.itertuples():
        keep.append(previous<=i.origin.ordinal)
        if keep[-1]:previous=i.final.ordinal
    v["separate"]=keep
    return v
def run():
    a=inputs()
    z=pd.concat([forecast(d,k[0]) for k,d in a.groupby(["asset","mode","window","h"])],ignore_index=True)
    path=Path("r1180/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(z.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    out(z.groupby(["asset","mode","window","h"]).agg(n=("origin","size"),start=("origin","min"),last=("origin","max"),
         runs=("episode","nunique"),rest=("rest","nunique"),separate=("separate","sum"),active=("shock",lambda x:(x>0).sum())).reset_index(),"r1181/support.csv")
    print(len(z))
if __name__=="__main__":run()

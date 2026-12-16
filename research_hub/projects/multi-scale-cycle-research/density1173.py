"""FUTURE-DISTRIBUTION 1.0. Training ranks only. Empirical weighted predictive CDFs."""
from disjoint1160 import pd,np,stock,bond,out
from turn422 import ridge
from pathlib import Path
import gzip
s=["preceding","earlier","single"]
c=s+stock+bond
extra=["other","policy","policy93","credit","demand"]
cols=c+extra
def ranks(x,test):
    n=len(x)
    r=[]
    for k in range(x.shape[1]):
        z=np.sort(x[:,k])
        a=np.r_[x[:,k],test[k]]
        q=(np.searchsorted(z,a,side="left")+np.searchsorted(z,a,side="right"))/(2*n)
        r.append(q[:-1]-q[-1])
    return np.column_stack(r)
def weights(r):
    w=np.exp(-6*(r*r).mean(axis=1))
    return w/w.sum()
def score(values,w,truth,check):
    # Values already in sorted order. Each unordered pair appears once.
    mass=np.cumsum(w)
    pair=w@(values*mass-np.cumsum(w*values))
    e=w@np.abs(values-truth)-pair
    if check:
        exact=w@np.abs(values-truth)-.5*(w@np.abs(values[:,None]-values[None,:])@w)
        assert abs(e-exact)<1.e-9
    assert e>=-1e-10 and np.all(np.diff(values)>=0)
    a=values[np.searchsorted(mass+1.e-13,.1)]
    b=values[np.searchsorted(mass+1.e-13,.9)]
    return dict(crps=e,ess=1/(w@w),q10=a,q90=b,lower_loss=(truth-a)*(.1-float(truth<a)),
                   upper_loss=(truth-b)*(.9-float(truth<b)),covers=int(a<=truth<=b))
def forecast(v):
    x=v[cols].to_numpy()
    y=(v.realized/v.h).to_numpy()
    m=v.mature.to_numpy(dtype="datetime64[ns]")
    o=v.origin.to_numpy(dtype="datetime64[ns]")
    n=np.searchsorted(m,o,side="left")
    rows=[]
    for i in np.flatnonzero(n>=60):
        t=n[i];assert m[t-1]<o[i]
        idx=np.argsort(y[:t],kind="stable")
        a=y[:t][idx];truth=y[i]
        w=np.full(t,1/t)
        r=ranks(x[:t],x[i])
        ref=score(a,w,truth,True)
        row=v.iloc[i]
        info=dict(asset=row.asset,regime=row.regime,h=row.h,origin=row.origin,start=row.start,end=row.end,mature=row.mature,
                  n_train=t,last=pd.Timestamp(m[t-1]),truth=truth,low=ref["q10"],high=ref["q90"],lower=int(truth<ref["q10"]),
                  upper=int(truth>ref["q90"]))
        options={"U":(a,w)}
        for name,fields in [("S",s),("C",c),("Sx",s+extra),("Cx",c+extra)]:
            j=[cols.index(k) for k in fields]
            options[name]=(a,weights(r[:,j])[idx])
            fit=ridge(x[:t,j],y[:t],x[i,j])
            options["R"+name]=(a+fit-a.mean(),w)
        for name,(b,g) in options.items():
            stats=score(b,g,truth,i%13==0)
            lower=g[b<info["low"]].sum();upper=g[b>info["high"]].sum()
            assert 0<=lower+upper<=1.00000001
            rows.append(dict(**info,model=name,**stats,p_lower=lower,p_upper=upper,
                lower_brier=(lower-info["lower"])**2,upper_brier=(upper-info["upper"])**2,
                alert_lower=int(lower>.1+1e-12),alert_upper=int(upper>.1+1e-12)))
    return rows
def run():
    v=pd.read_csv("r1159/panel.csv",parse_dates=["origin","start","end","mature"]).dropna(subset=cols+["realized"])
    parts=[]
    for k,g in v.groupby(["asset","regime","h"]):
        parts.extend(forecast(g.sort_values("origin")))
    d=pd.DataFrame(parts)
    assert d.notna().all().all() and (d["last"]<d.origin).all()
    path=Path("r1171/paths.csv.gz");path.parent.mkdir(exist_ok=True)
    path.write_bytes(gzip.compress(d.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    out(d.groupby(["asset","regime","h","model"]).agg(n=("truth","size"),low=("ess","min"),median=("ess","median"),
        lower=("lower","sum"),upper=("upper","sum")).reset_index(),"r1172/weights.csv")
    out(d.groupby(["asset","regime","h","model"])[["crps","lower_loss","upper_loss","lower_brier","upper_brier","covers"]].mean().reset_index(),"r1173/metrics.csv")
    print(len(d))
if __name__=="__main__":run()

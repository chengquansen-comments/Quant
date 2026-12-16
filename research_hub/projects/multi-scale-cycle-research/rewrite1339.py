"""CREDIT-REWRITE-ASSETS. All target models run on identical credit-revision dates."""
from rewrite1338 import pd,np,out,store,Path
from predict956 import nonoverlap
keys=["asset","h","clock","delay"]
def source():
    x=pd.read_csv("r1334/inputs.csv",parse_dates=["version"])
    ch=pd.read_csv("r1334/changes.csv",parse_dates=["version","prior"])
    z=x[["version"]].assign(old_credit=x.credit.shift(),old_risk=x.risk.shift(),credit4=x.credit4.shift(),risk4=x.risk4.shift())
    for k in ["credit","risk"]:
        v=ch[ch.axis==k][["version","prior","revision","move","weeks","old"]].copy()
        v.columns=["version",k+"_prior",k+"_revision",k+"_move",k+"_weeks",k+"_old"]
        z=z.merge(v,on="version",validate="one_to_one")
    assert np.allclose(z.old_credit,z.credit_old) and np.allclose(z.old_risk,z.risk_old)
    assert z.credit_prior.equals(z.risk_prior)
    z=z[z.credit_weeks.eq(z.risk_weeks)&z.credit_weeks.gt(0)].copy()
    z["prior"]=z.credit_prior
    z["weeks"]=z.credit_weeks
    z["day"]=z.version
    z=z.dropna(subset=["credit4","risk4"])
    out(z,"r1339/information.csv")
    p=pd.read_csv("r1338/paths.csv.gz",parse_dates=["day"])
    for f in ["control","visible","origin","end","mature"]:p[f]=pd.to_datetime(p[f],format="mixed",utc=True)
    a=p.merge(z,on="day",validate="many_to_one")
    assert (a.control<=a.visible).all() and (a.visible<=a.origin).all() and (a.origin<a.end).all()
    return a
small=["r21","v21","old_credit","old_risk","credit_move","risk_move","risk_revision"]
big=small+["r5","r63","v5","v63","r2","weeks","credit4","risk4"]
extra=["credit_revision"]
def predict(g):
    v=g.sort_values("origin")
    assert v.origin.is_unique and v.mature.is_monotonic_increasing
    ycols=["target"]+(["vol"] if v.h.iloc[0]>=5 else [])
    y=v[ycols].to_numpy()
    X=v[big+extra].to_numpy()
    assert np.isfinite(y).all() and np.isfinite(X).all()
    n=np.searchsorted(v.mature.to_numpy(dtype="datetime64[ns]"),v.origin.to_numpy(dtype="datetime64[ns]"),side="left")
    ix=np.flatnonzero(n>=104)
    z=v.iloc[ix][keys+["day","origin","end","mature","weeks","credit_revision","v21"]].copy()
    z["last"]=v.mature.iloc[n[ix]-1].array
    z["n_train"]=n[ix]
    z["separate"]=nonoverlap(z)
    assert (z["last"]<z.origin).all()
    rows=[]
    # Reuse identical training prefixes for the four nested regressions.
    cols=[list(range(len(small))),list(range(len(big))),list(range(len(small)))+[len(big)],list(range(len(big)+1))]
    for i in ix:
        t=n[i]
        xx=X[:t];target=y[:t];mu=target.mean(axis=0)
        avg=xx.mean(axis=0);sd=xx.std(axis=0);sd[sd<1.e-12]=1
        a=(xx-avg)/sd
        test=(X[i]-avg)/sd
        gram=a.T@a+4*np.eye(a.shape[1])
        cross=a.T@(target-mu)
        p=[mu+test[j]@np.linalg.solve(gram[np.ix_(j,j)],cross[j]) for j in cols]
        rows.append(np.column_stack([y[i],mu]+p))
    items=[];est=np.stack(rows)
    for j,measure in enumerate(ycols):
        a=z.copy()
        a["measure"]=measure
        a["hold"]=0. if j==0 else a.v21
        a[["y","U","S","C","Sx","Cx"]]=est[:,j,:]
        items.append(a.drop(columns="v21"))
    return items
def run():
    x=source()
    paths=[]
    for name,v in x.groupby(keys):
        for sample,a in [("all",v),("since2018",v[(v.day.dt.year>=2018)&(v.prior.dt.year>=2018)])]:
            paths.extend(r.assign(sample=sample) for r in predict(a))
    p=pd.concat(paths,ignore_index=True)
    for name,g in p.groupby("measure"):
        store(g,f"r1339/{name}.csv.gz")
    print(p.groupby(["sample","measure"]).size())
if __name__=="__main__":run()

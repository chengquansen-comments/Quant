"""PAYROLL-POLICY 1.0. Policy probabilities and net moves are separate labels."""
from next1049 import pd,np,out
from predict956 import nonoverlap
from effects959 import indices,variables
from turn422 import ridge
S=["cum93","cum365","direction","age"]
C=S+["policy","level","prior","center","DGS2","DGS10","DGS2change","DGS10change"]
key=["regime","mode","h","task"]
def fit(g,task):
    g=g.sort_values("origin")
    o=g.origin.to_numpy(dtype="datetime64[ns]");m=g.mature.to_numpy(dtype="datetime64[ns]")
    count=np.searchsorted(m,o,side="left")
    binary=task!="net"
    y=(g.direct.eq(1 if task=="up" else -1).astype(float) if binary else g.move).to_numpy()
    use=count>=60
    if binary:
        pos=np.r_[0,y.cumsum()][count]
        use &= (pos>=3)&(count-pos>=3)
    ix=np.where(use)[0]
    z=g.iloc[ix][["regime","mode","origin","period","h","start","end","mature","side","first","direct","reverse"]].copy()
    z["task"]=task
    z["last"]=pd.to_datetime(m[count[ix]-1])
    z["n_train"]=count[ix]
    assert (z["last"]<z.origin).all()
    z["truth"]=y[ix]
    z["U"]=[y[:count[i]].mean() for i in ix]
    z["hold"]=.5 if binary else 0.
    z["measure"]="direction" if binary else "return"
    for name,cols in [("S",S),("C",C),("Sx",S+["v1","v2"]),("Cx",C+["v1","v2"])]:
        X=g[cols].to_numpy(float)
        v=np.array([ridge(X[:count[i]],y[:count[i]],X[i]) for i in ix])
        z[name]=np.clip(v,.01,.99) if binary else v
    z["separate"]=nonoverlap(z.assign(origin=z.start))
    return z
def connect(z):
    b=pd.read_csv("r1038/origins.csv.gz")
    b=b[(b.measure=="return")&b.asset.isin(["DGS2","DGS10"])&(b["sample"]=="all")]
    rows=[]
    for (reg,h),g in z[(z.task=="net")&(z["mode"]=="base")].groupby(["regime","h"]):
        n={30:21,90:63,180:126,365:252}[h]
        for asset,d in b[(b.h==n)&(b.regime==reg)].groupby("asset"):
            m=g.merge(d,on="period",validate="one_to_one",suffixes=("","_bond"))
            a=(m.C-m.truth)**2;delta=a-(m.Cx-m.truth)**2
            c=(m.C_bond-m.truth_bond)**2;diff=c-(m.Cx_bond-m.truth_bond)**2
            rows.append(dict(regime=reg,days=h,sessions=n,asset=asset,n=len(m),net_gain=delta.sum()/a.sum(),market_gain=diff.sum()/c.sum(),
                   both=(delta.gt(0)&diff.gt(0)).sum(),rank=delta.rank().corr(diff.rank()),opposing=(m.truth*m.truth_bond>0).sum(),
                   nonzero=(m.truth*m.truth_bond!=0).sum()))
    out(pd.DataFrame(rows),"r1053/paired.csv")
def run():
    inputs=pd.read_csv("r1048/known.csv")
    labels=pd.read_csv("r1048/labels.csv")
    d=inputs.merge(labels,on=["period","origin"])
    for col in ["origin","start","end","mature"]:d[col]=pd.to_datetime(d[col])
    assert not d.duplicated(["regime","mode","origin","h"]).any()
    z=pd.concat([fit(v,task) for _,v in d.groupby(key[:-1]) for task in ["net","up","down"]],ignore_index=True)
    out(z,"r1050/paths.csv")
    scores=[]
    for k,v in z.groupby(key):
        g=v.assign(origin=v.start)
        r=indices(g,g)
        for j in ["C","S"]:
            del r[j+"_delay"];del r[j+"_delay_n"]
        up=v[v.direct==1]["first"].nunique();down=v[v.direct==-1]["first"].nunique()
        if min(up,down)<10:r.update(outcome="BLOCKED",pass_screen=False)
        scores.append(dict(zip(key,k),moves_up=up,moves_down=down,unique_turns=v.reverse.nunique(),**r))
    s=pd.DataFrame(scores)
    out(s[s.task=="net"],"r1051/net.csv")
    out(s[s.task!="net"],"r1052/probability.csv")
    result=[]
    for (task,h),v in s.groupby(["task","h"]):
        assert len(v)==4
        passes=v.pass_screen.all()
        result.append(dict(id=f"JOBS-POLICY-{task}-{h}",asset="FED_TARGET",h=h,task=task,n=v.n.min(),
                      independent=v.independent.min(),skill=v.C_gain.min(),S_min=v.S_gain.min(),best=v.C_gain.max(),
                      passes=v.pass_screen.sum(),pass_screen=passes,
                      outcome="BLOCKED" if (v.outcome=="BLOCKED").any() else "EXPLORATORY" if passes else "REJECTED"))
    out(pd.DataFrame(result),"r1053/scores.csv")
    connect(z)
    print(len(z),s.groupby(["task","outcome"]).size())
    print(s[s.pass_screen][key+["n","S_gain","C_gain"]].to_string(index=False))
if __name__=="__main__":run()

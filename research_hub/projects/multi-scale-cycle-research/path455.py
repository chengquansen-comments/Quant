"""US-PATH-DISTRIBUTION v1.0. Causal joint residual resampling with no interpolation."""
from expect429 import survey,load,np,pd,Path,out,metrics,valid,reversal
methods=["S","C","H","now"]
def momentum(steps):
    return np.convolve(steps,[.5,.5,-.5,-.5],mode="valid")
def trajectories(f,k,level):
    rows=[]; scenario={}
    for q,r in f.iterrows():
        if not np.isfinite(r[k]):continue
        old=400*np.diff(np.log(level.loc[q-5:q-1,q].values))
        assert len(old)==4
        actual=momentum(old)[0]
        assert np.sign(actual)==np.sign(r[k])
        row={"q":q,"actual":actual}
        rows.append(row)
        if not np.isfinite(r[k+"now"]):continue
        market=100*np.log1p(r[[k+"now",k+"next",k+"then"]].to_numpy(float)/100)
        future={"S":np.zeros(3),"C":np.repeat(old.mean(),3),"H":market,"now":np.r_[market[0],old.mean(),old.mean()]}
        scenario[q]={m:momentum(np.r_[old,w])[1:] for m,w in future.items()}
        new=np.array([f.at[q+j,k+"first"] if q+j in f.index else np.nan for j in range(3)])
        scenario[q]["first"]=momentum(np.r_[old,100*np.log1p(new/100)])[1:]
    series=pd.DataFrame(rows).set_index("q").actual.reindex(f.index)
    return series,scenario
def roll(s,paths,k,h):
    d=h+1
    origins=[]; rows=[]
    for q,v in paths.items():
        target=s.loc[q+1:q+d].values
        if len(target)!=d or not np.isfinite(target).all():continue
        ref=np.sign(s[q])
        def hit(values):
            return ((np.sign(values[...,:h-1])==ref).all(axis=-1)&(np.sign(values[...,h-1:])==-ref).all(axis=-1)).astype(float)
        y=float(hit(target))
        train=[r for r in origins if r["mature"]<q]
        if len(train)>=40:
            r=dict(origin=q,mature=q+d,last=train[-1]["mature"],n_train=len(train),axis=k,h=h,
                   y=y,sign=ref,U=np.mean([t["y"] for t in train]))
            for name in methods:
                residuals=np.stack([t[name] for t in train])
                prob=hit(v[name][:d]+residuals)
                r[name]=(prob.sum()+.5)/(len(prob)+1)
            r["Sx"]=r["Cx"]=r["H"]
            rows.append(r)
        origins.append(dict(mature=q+d,y=y,**{name:target-v[name][:d] for name in methods}))
    a=pd.DataFrame(rows)
    assert (a["last"]<a.origin).all() and (a.mature<=pd.Period("2026Q3")).all()
    assert np.array_equal(a.y,reversal(s,h).loc[a.origin])
    return a
def analyze(s,paths,k):
    cuts=[]
    for q,v in paths.items():
        for j in (1,2,3):
            if q+j not in s or pd.isna(s[q+j]):continue
            actual=s[q+j]
            cuts.append(dict(axis=k,origin=q,h=j,actual=actual,
                             **{m:v[m][j-1] for m in [*methods,"first"]}))
    return pd.DataFrame(cuts)
def compare(k,h,a):
    r=metrics(a)
    early=a[a.origin.dt.year<2000]
    late=a[a.origin.dt.year>=2000]
    npos=int(a.y.sum())
    down=int(((a.y==1)&(a.sign==1)).sum())
    ok=valid(r) and min(r["S_gain"],r["C_gain"])>=.01
    for name,b in [("early",early),("late",late)]:
        for key in ["S","C"]:
            v=1-((b.H-b.y)**2).sum()/((b[key]-b.y)**2).sum()
            r[name+"_"+key]=v
            ok=ok and v>0
    support=len(a)>=100 and npos>=30 and min(down,npos-down)>=10
    return dict(id=k+"-"+str(h),asset="US_"+k,n=len(a),positive=npos,down=down,skill=r["C_gain"],
                pass_screen=bool(ok and support),outcome="BLOCKED" if not support else "EXPLORATORY" if ok else "REJECTED",**r)
def overlaps(a):
    prior=pd.read_csv("r428/predictions.csv")
    prior.origin=pd.PeriodIndex(prior.origin,freq="Q")
    x=a.merge(prior[["axis","h","origin","y","S","C","Sx","Cx","mechanical"]],on=["axis","h","origin"],validate="1:1",suffixes=("","_old"))
    assert x.y.eq(x.y_old).all()
    rows=[]
    for (k,h),z in x.groupby(["axis","h"]):
        r=dict(axis=k,h=h,n=len(z),economic_lead_quarters=h-1)
        for m in ["U","S","C","H","now","S_old","C_old","Sx_old","Cx_old","mechanical"]:
            r[m]=((z[m]-z.y)**2).mean()
        rows.append(r)
    return pd.DataFrame(rows)
def main():
    f=survey()
    stats=[];forecasts=[];errors=[]
    for k,levels in zip("gp",load()):
        s,p=trajectories(f,k,levels)
        errors.append(analyze(s,p,k))
        for h in [1,2]:
            z=roll(s,p,k,h)
            forecasts.append(z)
            stats.append(compare(k,h,z))
    f=pd.concat(forecasts,ignore_index=True)
    checks=[]
    for (k,h),g in pd.concat(errors).groupby(["axis","h"]):
        z=g.dropna()
        for m in methods:
            prediction=z["first"]-z[m]
            revision=z.actual-z["first"]
            mse=np.mean((z.actual-z[m])**2)
            assert abs(np.mean(prediction**2+revision**2+2*prediction*revision)-mse)<1e-9
            checks.append(dict(axis=k,h=h,model=m,n_total=len(g),n=len(z),mse=mse,first_mse=np.mean(prediction**2),
               revision_mse=np.mean(revision**2),cross=np.mean(2*prediction*revision),
               flip=(z["first"]*z.actual<0).sum()))
    out(pd.DataFrame(checks),"r452/parts.csv")
    out(f.drop(columns=["Sx","Cx"]),"r453/predictions.csv")
    scores=pd.DataFrame(stats)
    out(scores,"r453/scores.csv")
    out(overlaps(f),"r454/common.csv")
    details=[]
    for (k,h),a in f.groupby(["axis","h"]):
        for name,b in [("all",a),("down",a[a.sign==1]),("up",a[a.sign==-1])]:
            r={m:((b[m]-b.y)**2).mean() for m in ["H","C","now"]}
            details.append(dict(axis=k,h=h,group=name,n=len(b),C_to_now=r["C"]-r["now"],now_to_H=r["now"]-r["H"],**r))
    out(pd.DataFrame(details),"r455/attribution.csv")
    print(scores[["id","n","positive","S_gain","C_gain","C_trim","early_C","late_C","outcome"]].to_string(index=False))
if __name__=="__main__": main()

"""PRICE-FIRST-WATCH 1.0, CC BY 4.0 derived from Cleveland Fed Inflation Nowcasting."""
from turn422 import pd,np,out,ridge
def counts(y,signal):
    pred=signal.ge(.5)
    return dict(n=len(y),events=y.sum(),hits=int(y[pred].sum()),miss=int(y[~pred].sum()),
        false_alert=int(pred.sum()-y[pred].sum()),correct=int(y.eq(pred).sum()))
def roll(d):
    a=d.sort_values("origin").copy()
    assert a.issued.is_monotonic_increasing and a.month.is_unique
    a["gap"]=a.estimate-a["median"]
    simple=["phase","cut","frequency"]
    controls=simple+["avg3","avg12"]
    rows=[]
    for i,r in a.iterrows():
        old=a[a.issued<r.origin]
        if len(old)<36:continue
        e=old.actual-old.estimate
        p=((e+r.estimate-r.cut)*r.phase<0).mean()
        t=old[old.watch==r.watch]
        info=dict(**r.to_dict(),n_train=len(old),as_of=old.issued.max(),n_model=len(t),empirical=p,half=.5)
        if len(t)>=36:
            info.update(U=t.y.mean())
            for key,x in [("S",simple),("C",controls),("Sx",simple+["gap"]),("Cx",controls+["gap"])]:
                info[key]=np.clip(ridge(t[x].to_numpy(float),t.y.to_numpy(float),r[x].to_numpy(float)),0,1)
        rows.append(info)
    return pd.DataFrame(rows)
def finish(x):
    for name,d in x.groupby(["axis","month","delay"]):
        assert d.y.nunique()==1 and d.confirmed_next.nunique(dropna=False)==1
    d=x[x.y.eq(1)&~x.watch].copy()
    out(d.groupby(["axis","stage","delay"]).agg(warnings=("month","size"),observed=("confirmed_next","count"),
       persisted=("confirmed_next","sum"),caught=("call","sum"),caught_persisted=("confirmed_next",lambda y:y[d.loc[y.index,"call"].eq(1)].sum())).reset_index(),"r1290/persistence.csv")
    p=x.pivot(index=["axis","period","watch","y","delay"],columns="stage",values="call").dropna().reset_index()
    rows=[]
    for (k,w,l),v in p.groupby(["axis","watch","delay"]):
        for j in ["week","month","eve"]:
            # Month refers to the pivoted stage in this comparison
            f=v.release.ne(v[j])
            rows.append(dict(axis=k,watch=w,delay=l,stage=j,n=len(v),changes=f.sum(),corrected=v.loc[f,j].eq(v.loc[f,"y"]).sum(),
                     worsened=v.loc[f,j].ne(v.loc[f,"y"]).sum()))
    out(pd.DataFrame(rows),"r1287/drift.csv")
def score(c,ref):
    y=c.y
    yr=c.month.str[:4].astype(int)
    loss=(c[["U","frequency","half","empirical","S","C","Sx","Cx"]].sub(y,axis=0))**2
    avg=loss.mean()
    record=dict(**counts(y,c[ref]),years=yr.nunique(),first=c.origin.min(),last=c.origin.max(),brier=avg[ref],
       base_frequency=avg.frequency,base_U=avg.U,base_S=avg.S,base_C=avg.C,base_half=avg.half)
    enough=len(y)>=60 and yr.nunique()>=8 and min(y.sum(),len(y)-y.sum())>=15
    wins=True
    for key in ["S","C","U","frequency","half"]:
        if key=="C" and ref=="Sx" or key=="S" and ref=="Cx":continue
        gain=loss[key]-loss[ref]
        def ratio(mask):
            den=loss.loc[mask,key].sum()
            return gain[mask].sum()/den if den else np.nan
        plain=ratio(yr.notna());trim=ratio(~gain.index.isin(gain.nlargest(2).index))
        omit=min(ratio(yr.ne(i)) for i in yr.unique())
        clean=ratio(~yr.isin([2020,2021]))
        record.update({key+"_gain":plain,key+"_trim":trim,key+"_omit":omit,key+"_clean":clean})
        wins &= plain>=.01 and min(trim,omit,clean)>0
    return dict(**record,support=enough,good=enough and wins)
def run():
    x=pd.read_csv("r1286/windows.csv",parse_dates=["issued","origin","point"])
    x["period"]=x.month
    finish(x)
    items=[];paths=[]
    group=["axis","stage","delay"]
    for (k,t,l),a in x.groupby(group):
        paths.append(roll(a))
        for watch,d in a.groupby("watch"):
            for key in ["flat","carry","frequency","call"]:
                items.append(dict(axis=k,stage=t,delay=l,watch=watch,model=key,**counts(d.y,d[key]),
                     mae=(d.actual-d.estimate).abs().mean(),rmse=np.sqrt(((d.actual-d.estimate)**2).mean())))
    out(pd.DataFrame(items),"r1287/accuracy.csv")
    v=pd.concat(paths,ignore_index=True).drop(columns="period")
    assert (v.as_of<v.origin).all() and (v.issued>v.origin).all()
    v["common"]=v.groupby(["axis","month"]).Cx.transform("count").eq(8)
    out(v,"r1288/probabilities.csv")
    rows=[]
    for (k,t,l,w),a in v.groupby(group+["watch"]):
        rows.append(dict(axis=k,stage=t,delay=l,watch=w,**counts(a.y,a.empirical),brier=((a.y-a.empirical)**2).mean(),
             mechanical=((a.y-a.frequency)**2).mean(),half=.25))
    out(pd.DataFrame(rows),"r1288/empirical.csv")
    rows=[]
    for (k,t,l),a in v[~v.watch&v.Cx.notna()].groupby(group):
        for subset,d in [("all",a),("common",a[a.common])]:
            for ref in ["empirical","Sx","Cx"]:
                rows.append(dict(axis=k,stage=t,delay=l,sample=subset,model=ref,**score(d,ref)))
    s=pd.DataFrame(rows)
    out(s,"r1289/metrics.csv")
    rows=[]
    for (k,t),a in s.groupby(["axis","stage"]):
        for option,q in [("estimate",a[a.model!="empirical"]),("empirical",a[a.model=="empirical"])]:
            v=q[q.model.ne("Sx")&q.delay.eq(0)&q["sample"].eq("all")].iloc[0]
            supported=q.support.all() and len(q)==(8 if option=="estimate" else 4)
            passed=supported and q.good.all()
            rows.append(dict(id=f"FIRST-{k}-{t}-{option}",asset=k,stage=t,variant=option,n=v.n,events=v.events,
              skill=v.C_gain,simple=q[q.delay.eq(0)&q["sample"].eq("all")&q.model.ne("Cx")].iloc[0].S_gain,
              tests=len(q),successes=q.good.sum(),pass_screen=passed,outcome="BLOCKED" if not supported else "EXPLORATORY" if passed else "REJECTED"))
    out(pd.DataFrame(rows),"r1289/scores.csv")
if __name__=="__main__":run()

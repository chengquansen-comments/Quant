"""POST-RELEASE 1.0. Predeclared diagnostics and joint coverage, no selection of winning horizons."""
from predict956 import pd,np,out,nonoverlap,groups
from windows953 import main
key=["event","asset","regime","h","measure"]
variables=["U","hold","S","C","Sx","Cx"]
def gain(loss,b,mask):
    den=loss[mask,b].sum()
    return 1-loss[mask,b+2].sum()/den if den>1e-15 else np.nan
def clean_mask(y,o,e,extra=0):
    return (o>y+extra)|(e<y)
def indices(g,delay):
    y=g.truth.to_numpy()
    old=g[variables].to_numpy()
    loss=(old-y[:,None])**2
    mae=abs(old-y[:,None]).mean(axis=0)
    n=len(y)
    starts=g.origin.to_numpy(dtype="datetime64[ns]")
    stops=g.end.to_numpy(dtype="datetime64[ns]")
    years=g.origin.dt.year.to_numpy()
    final=g.mature.dt.year.to_numpy()
    pair=np.where(stops[:,None]<=starts[None,:])
    disjoint=g.separate.to_numpy(bool)
    binary=g.measure.iloc[0]=="direction"
    info=dict(n=n,independent=disjoint.sum(),years=len(np.unique(years)),first=g.origin.iloc[0],last=g.origin.iloc[-1],
       plus=(g.side>0).sum(),minus=(g.side<0).sum(),flat=(g.side==0).sum(),
       mean=y.mean(),positive=(y>0).sum() if not binary else y.sum(), **dict(zip(variables,loss.mean(axis=0))))
    if binary:
        for name in ["U","C","Cx","S","Sx"]:
            info[name+"_accuracy"]=float(((g[name].to_numpy()>.5)==(y==1)).mean())
    enough=n>=60 and info["independent"]>=20 and info["years"]>=8 and min(info["plus"],info["minus"])>=10
    if binary:enough=bool(enough and min(y.sum(),n-y.sum())>=15)
    ok=True
    masks=[clean_mask(yr,years,final) for yr in range(years.min(),final.max()+1)]
    for j,b in [(2,"S"),(3,"C")]:
        edge=loss[:,j]-loss[:,j+2]
        skill=gain(loss,j,np.ones(n,bool))
        if len(pair[0]):
            peak=np.argmax(edge[pair[0]]+edge[pair[1]])
            mask=np.ones(n,bool)
            mask[[pair[0][peak],pair[1][peak]]]=False
            trim=gain(loss,j,mask)
        else:trim=np.nan
        annual=[gain(loss,j,v) for v in masks if v.any()]
        data=dict(gain=skill,separate=gain(loss,j,disjoint),drop=trim,year=min(annual) if annual else np.nan,
             clean=gain(loss,j,clean_mask(2020,years,final,1)))
        if delay is not None:
            matched=delay[delay.period.isin(set(g.period))]
            v=(matched[variables].to_numpy()-matched.truth.to_numpy()[:,None])**2
            data["delay"]=gain(v,j,np.ones(len(v),bool))
            data["delay_n"]=len(v)
        else:data.update(delay=np.nan,delay_n=0)
        if not binary:
            data["mae"]=1-mae[j+2]/mae[j] if mae[j]>1.e-15 else np.nan
            ok &= mae[j+2]<min(mae[0],mae[1],mae[j])
        ok &= skill>=.01 and min(info["U"],info["hold"])>info[b+"x"] and all(data[z]>0 for z in ["separate","drop","year","clean","delay"])
        info.update({b+"_"+k:val for k,val in data.items()})
    info["pass_screen"]=bool(enough and ok)
    info["outcome"]="BLOCKED" if not enough else ("EXPLORATORY" if ok else "REJECTED")
    return info
def compare():
    a=pd.read_csv(".local/path956.csv")
    for k in ["origin","end","mature","last"]:a[k]=pd.to_datetime(a[k],utc=True,format="mixed")
    assert (a["last"]<a.origin).all() and (a.end<a.mature).all()
    a=a.sort_values(["event","asset","regime","mode","measure","h","origin"])
    late={k:g for k,g in a[a["mode"]=="delay"].groupby(key)}
    z=a[a["mode"]=="base"]
    rows=[];matched=[]
    for (event,asset,regime,metric),g in z.groupby(["event","asset","regime","measure"]):
        choices=main[1:] if metric=="risk" else main
        sets=[set(g[g.h==h].period) for h in choices]
        shared=set.intersection(*sets)
        for h,r in g.groupby("h"):
            label=dict(event=event,asset=asset,regime=regime,h=h,measure=metric)
            assert r.origin.is_monotonic_increasing and r.period.is_unique
            comp=indices(r,late.get((event,asset,regime,h,metric)))
            rows.append({**label,**comp})
            if h in choices and shared:
                b=r[r.period.isin(shared)]
                m=b[variables].sub(b.truth,axis=0).pow(2).mean()
                info=dict(**label,n=len(b),independent=nonoverlap(b).sum(),mean=b.truth.mean(),S_gain=1-m.Sx/m.S,
                    C_gain=1-m.Cx/m.C,U=m.U,hold=m.hold,Sx=m.Sx,Cx=m.Cx,C=m.C,S=m.S)
                if metric=="direction":
                    info["accuracy"]=((b.Cx>.5)==(b.truth==1)).mean()
                    info["accuracy_C"]=((b.C>.5)==(b.truth==1)).mean()
                matched.append(info)
    result=pd.DataFrame(rows)
    assert result[["C_gain","S_gain"]].notna().all().all()
    out(result,"r957/comparisons.csv")
    out(pd.DataFrame(matched),"r958/common.csv")
    out(result.groupby(["event","measure","outcome"]).size().rename("n").reset_index(),"r959/inventory.csv")
    print(result.groupby(["measure","outcome"]).size())
    print(result[result.pass_screen][key+["n","S_gain","C_gain"]].to_string(index=False))
if __name__=="__main__":compare()

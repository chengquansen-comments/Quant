"""EA-BANK-PRICES 1.1. Forecast future bank lending costs, isolating policy information not yet in the economic month."""
from transmission1754 import pd,np,out,Path,turns
from eurofx1510 import ridge,nonoverlap,store
day=pd.Timedelta(days=1)
axes=["firm","home"]
def prepare():
    prior=pd.read_csv("r1755/first.csv").melt(id_vars=["period","day"],value_vars=axes,var_name="axis",value_name="rate")
    recent=pd.read_csv("r1750/rates.csv").query("axis in ['firm','home']")
    v=pd.concat([prior,recent[prior.columns]],ignore_index=True)
    v["day"]=pd.to_datetime(v.day)
    v=v.merge(pd.read_csv("r1749/latest.csv"),on=["period","axis"],validate="one_to_one").sort_values(["axis","period"])
    assert len(v)==320
    for k in ["rate","snapshot"]:
        v[k]=(100*v[k]).round(4)
        v[k+"_diff"]=v.groupby("axis")[k].diff().round(4)
        v[k+"_turn"]=v.groupby("axis")[k+"_diff"].transform(turns)
    v["changed"]=v.rate!=v.snapshot
    v["flipped"]=v.rate_diff.notna()&(np.sign(v.rate_diff)!=np.sign(v.snapshot_diff))
    v["turned"]=v.rate_turn!=v.snapshot_turn
    out(v,"r1756/prices.csv")
    print(v.groupby("axis")[["changed","flipped","turned"]].sum())
    x=v.pivot(index=["period","day"],columns="axis",values="rate").reset_index()
    assert x.period.tolist()==pd.period_range("2013-07","2026-10",freq="M").astype(str).tolist()
    x["month_end"]=pd.PeriodIndex(x.period,freq="M").end_time.normalize()
    x["dfirm"]=x.firm.diff();x["dhome"]=x.home.diff()
    m=pd.read_csv("r1217/map.csv",parse_dates=["effective"]).set_index("effective").level
    p=pd.read_csv("r1500/policy.csv",parse_dates=["decision"]).set_index("decision")
    b=pd.read_csv("r1517/calendar.csv",parse_dates=["decision"])
    b=b.merge(pd.read_csv("r1499/information.csv")[["period","supplyB3","demandB3"]],on="period").dropna(subset=["decision"])
    b=b[["decision","supplyB3","demandB3"]].sort_values("decision").rename(columns={"decision":"credit_day"})
    t=pd.merge_asof(x,b,left_on="day",right_on="credit_day")
    t["policy_month"]=100*m.reindex(x.month_end,method="ffill").to_numpy()
    t["policy_old"]=100*m.reindex(x.month_end-93*day,method="ffill").to_numpy()
    t["net"]=(t.policy_month-t.policy_old).round(6)
    policy=p.reindex(x.day,method="ffill")
    t["policy_now"]=100*policy.rate.to_numpy();t["episode"]=policy.episode.to_numpy()
    t["pending"]=(t.policy_now-t.policy_month).round(6)
    t["ok"]=(t.day<=p.index.max())&~t.day.between("2014-01-01","2014-04-30")&t.dfirm.notna()
    t.loc[t.day>p.index.max(),["policy_month","policy_old","net","policy_now","episode","pending"]]=np.nan
    t.loc[t.day.between("2014-01-01","2014-04-30"),["credit_day","supplyB3","demandB3"]]=np.nan
    out(t,"r1757/calendar.csv")
    return t
def outcomes(t):
    z=t.set_index("period")
    g=t[t.ok].copy()
    for k in axes:
        other=axes[1-axes.index(k)]
        for h in (1,3,6,12):
            a=g.copy()
            a["month"]=(a.day.dt.to_period("M")+h).astype(str)
            a["mature"]=a.month.map(z.day)
            a["truth"]=a.month.map(z[k])-a[k]
            a["target"]=k;a["h"]=h
            a["rate"]=a[k];a["other"]=a[other]
            a["carry"]=a["d"+k];a["second"]=a["d"+other]
            a["zero"]=0.
            yield a
def fit(g):
    a=g.dropna(subset=["mature"]).sort_values("day")
    assert a.mature.is_monotonic_increasing and (a.day<pd.PeriodIndex(a.month,freq="M").start_time).all()
    n=np.searchsorted(a.mature.values,a.day.values,side="left")
    ix=np.flatnonzero(n>=36)
    z=a.iloc[ix].copy()
    z["n_train"]=n[ix];z["latest"]=a.mature.iloc[n[ix]-1].array
    assert (z.latest<z.day).all()
    y=a.truth.to_numpy()
    z["U"]=[np.mean(y[:n[i]]) for i in ix]
    s=["rate","carry","policy_month"]
    c=s+["other","second","net","supplyB3","demandB3"]
    for k,values in [("S",s),("C",c),("Sx",s+["pending"]),("Cx",c+["pending"])]:
        x=a[values].to_numpy(float)
        assert np.isfinite(x).all()
        z[k]=[ridge(x[:n[i]],y[:n[i]],x[i]) for i in ix]
    return z
def assess(g):
    z=g.sort_values("day").reset_index(drop=True)
    sep=nonoverlap(z.assign(origin=z.day,end=z.mature+day))
    upper=z[z.pending>0];lower=z[z.pending<0]
    i,j=np.where(z.mature.values[:,None]<z.day.values[None,:])
    first=z.day.dt.year;last=z.mature.dt.year
    phases=min(upper.episode.nunique(),lower.episode.nunique())
    support=len(z)>=80 and first.nunique()>=8 and sep.sum()>=20 and min(len(upper),len(lower))>=8 and phases>=3
    result=dict(n=len(z),distinct=z.mature.nunique(),years=first.nunique(),independent=sep.sum(),up=len(upper),
          down=len(lower),cycle_up=upper.episode.nunique(),cycle_down=lower.episode.nunique(),support=support)
    ok=support
    for p,label in [(2,"mse"),(1,"mae")]:
        loss=z[["zero","U","carry","pending","S","C","Sx","Cx"]].sub(z.truth,axis=0).abs()**p
        avg=loss.mean()
        pooled=loss.groupby(z.month).mean().mean()
        result.update({label+"_"+k:v for k,v in avg.items()})
        for b in ("S","C"):
            diff=(loss[b]-loss[b+"x"]).to_numpy()
            peak=np.argmax(diff[i]+diff[j])
            def gain(mask):return diff[mask].sum()/loss.loc[mask,b].sum()
            effects=dict(full=gain(first.notna()),sep=gain(sep),equal=1-pooled[b+"x"]/pooled[b],
                  trim=gain(~np.isin(np.arange(len(z)),[i[peak],j[peak]])),
                  year=min(gain((last<y)|(first>y)) for y in range(first.min(),last.max()+1)),
                  episode=min(gain(z.episode!=e) for e in z.episode.unique()))
            result.update({label+"_"+b+"_"+k:v for k,v in effects.items()})
            ok &= avg[b+"x"]<avg.iloc[:4].min() and (p==1 or effects["full"]>=.01) and min(effects.values())>0
    return dict(**result,pass_screen=bool(ok))
def run():
    for n in range(1756,1762):Path("r"+str(n)).mkdir(exist_ok=True)
    v=pd.concat(list(outcomes(prepare())),ignore_index=True)
    keys=["target","h"]
    out(v.groupby(keys).agg(potential=("day","size"),n=("mature","count"),labels=("mature","nunique")).reset_index(),"r1758/support.csv")
    a=pd.concat([fit(g) for _,g in v.groupby(keys)],ignore_index=True)
    store(a,"r1759/paths.csv.gz")
    d=pd.DataFrame([dict(zip(keys,name),**assess(g)) for name,g in a.groupby(keys)])
    d["relative"]=1-d.mse_Cx/d[["mse_carry","mse_zero","mse_U","mse_pending"]].min(axis=1)
    out(d,"r1760/comparison.csv")
    x=d.rename(columns={"target":"asset","mse_C_full":"skill","mse_S_full":"simple"})
    x["id"]="EA-MIR-"+x.asset+"-"+x.h.astype(str)
    x["outcome"]=np.select([~x.support,x.pass_screen],["BLOCKED","EXPLORATORY"],default="REJECTED")
    cols=["asset","h","n","independent","up","down","cycle_up","cycle_down","skill","simple","relative","pass_screen","outcome"]
    out(x[["id"]+cols],"r1761/scores.csv")
    print(x[cols].round(4).to_string(index=False))
if __name__=="__main__":run()

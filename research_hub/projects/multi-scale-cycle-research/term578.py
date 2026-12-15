"""US-CURVE-RISK. Fixed equity horizons, no NBER state in predictors."""
from monthly441 import panel,axes,out,Path,np,pd,runs
from dating565 import data,checks
from long436 import assets
from turn422 import valid,metrics,ridge
def rate_history(f):
    bill=data("TB3MS").shift(2)
    slope=(data("GS10")-data("TB3MS")).shift(2).round(9)
    rates=pd.DataFrame(dict(short=bill,dshort=bill.diff(3),gap=slope))
    a=f[["slope"]].join(rates)
    for name in ["slope","gap"]:
        s=a[name]
        a[name+"_turn"]=s.lt(0)&s.shift(1).lt(0)&s.shift(2).ge(0)
    a["bp"]=100*(a.slope-a.gap)
    a["flip"]=a.slope*a.gap<0
    out(a.reset_index().rename(columns={"index":"known"})[["known","slope_turn","gap_turn","bp","flip"]],"r572/calendar.csv")
    return rates
def profile(s,f):
    x=s.to_numpy()
    w=np.lib.stride_tricks.sliding_window_view(x,12)
    price=np.column_stack([np.zeros(len(w)),w.cumsum(axis=1)])
    draw=np.max(np.maximum.accumulate(price,axis=1)-price,axis=1)
    r=pd.DataFrame(dict(year=w.sum(axis=1),short_return=w[:,-3:].sum(axis=1),
        rms=np.sqrt((w**2).mean(axis=1)),dd=draw),index=s.index[11:])
    a=r.shift(1)
    a["gain"]=r.year.shift(-12)
    a["loss"]=r.dd.shift(-12)
    a["mature"]=a.index+13
    a=a[a.mature<=pd.Period("2026-11")].dropna()
    return a.join(f)
def predict(g,i):
    risk=i in (575,577)
    s=["year","rms"]
    c=s+["short_return","dd","short","dshort"]
    if i<=575:
        extra=["gap"]
        minimum=120
    else:
        s+=["slope"]
        c+=["slope"]
        extra=axes
        minimum=84
    a=g.dropna(subset=c+extra)
    y=a.loss.to_numpy() if risk else a.gain.lt(0).to_numpy(float)
    matrix=a[c+extra].to_numpy(float)
    idx={k:[(c+extra).index(v) for v in cols] for k,cols in [("S",s),("C",c),("Sx",s+extra),("Cx",c+extra)]}
    rows=[]
    for j,t in enumerate(a.index):
        n=a.index.searchsorted(t-13,side="left")
        if n<minimum:continue
        y0=y[:n]
        if not risk and min(y0.sum(),n-y0.sum())<10:continue
        d=dict(origin=t,last=a.mature.iloc[n-1],mature=t+13,n_train=n,y=y[j],U=y0.mean())
        assert d["last"]<t
        for k,l in idx.items():
            v=ridge(matrix[:n,l],y0,matrix[j,l])
            d[k]=v if risk else np.clip(v,.01,.99)
        rows.append(d)
    return pd.DataFrame(rows)
def analysis(z,i,k):
    annual=i in [575,577]
    detail=[]
    ok=True
    info={}
    for power in ([2,1] if annual else [2]):
        r=metrics(z,power)
        ok=ok and valid(r)
        loss=z[["S","Sx","C","Cx"]].sub(z.y,axis=0).abs().pow(power)
        for b in ["S","C"]:
            diff=loss[b]-loss[b+"x"]
            totals=diff.rolling(12).sum().to_numpy()
            total,l,j=max((totals[l]+totals[j],l,j) for l in range(11,len(z)-12) for j in range(l+12,len(z)))
            mask=np.ones(len(z),bool)
            mask[l-11:l+1]=False;mask[j-11:j+1]=False
            r["blocks_"+b]=(diff.sum()-total)/loss.loc[mask,b].sum()
            ok=ok and r["blocks_"+b]>0
        before=z.origin.dt.year<2000
        groups=[("early",before),("recent",~before),
                ("exclude_crisis",~(((z.origin.dt.year<=2001)&(z.mature.dt.year>=2000))|
                 ((z.origin.dt.year<=2009)&(z.mature.dt.year>=2008))|((z.origin.dt.year<=2021)&(z.mature.dt.year>=2020))))]
        for side in ["inv","positive"]:
            m=z.gap<0 if side=="inv" else z.gap>0
            groups.append((side,m))
        groups.extend(("phase"+str(p),z.origin.array.asi8%12==p) for p in range(12))
        count=0
        for label,mask in groups:
            if not mask.any():continue
            q=loss[mask].sum()
            gain=[1-q[b+"x"]/q[b] for b in ["S","C"]]
            if label in ["early","recent"] and min(before.sum(),(~before).sum())>0:
                ok=ok and min(gain)>0
            if label.startswith("phase"):count+=int(min(gain)>0)
            detail.append(dict(round=i,asset=k,power=power,subset=label,n=mask.sum(),
                S_gain=gain[0],C_gain=gain[1],S_total=q.S-q.Sx,C_total=q.C-q.Cx))
        r["phases"]=count
        ok=ok and count>=9
        info.update(r if power==2 else {"mae_"+name:val for name,val in r.items() if name not in ["years","first","final"]})
    end=None;sep=0
    for t in z.origin:
        if end is None or t>=end:sep+=1;end=t+12
    supported=sep>=30 and info["years"]>=20
    if not annual:
        ix=pd.PeriodIndex(z.loc[z.y==1,"origin"])
        info["events"]=len(ix)
        info["runs"]=len(ix.difference(ix+1))
        supported=supported and info["runs"]>=10 and min(len(ix),len(z)-len(ix))>=30
    return dict(id=k,asset=k,n=len(z),separated=sep,skill=info["C_gain"],pass_screen=bool(ok and supported),
         outcome="BLOCKED" if not supported else "EXPLORATORY" if ok else "REJECTED",**info),detail
def main():
    checks()
    m=panel()
    rates=rate_history(m)
    macro=rates.join(m[axes+["slope"]])
    mkt=assets()
    panels={k:profile(mkt[k],macro) for k in ["market","Chips","Banks","Gold","Oil","Util"]}
    groups=[]
    for name,g in panels.items():
        for sample,d in [("all",g),("from_archive",g.loc["1999-09":].dropna(subset=["slope"]))]:
            for sign in [-1,0,1]:
                b=d[np.sign(d["gap" if sample=="all" else "slope"])==sign]
                if len(b):
                    groups.append(dict(asset=name,sample=sample,sign=sign,n=len(b),
                        episodes=runs(np.sign(d["gap" if sample=="all" else "slope"])==sign),neg=b.gain.lt(0).sum(),
                        median_gain=b.gain.median(),mean_gain=b.gain.mean(),median_draw=b.loss.median()))
    out(pd.DataFrame(groups),"r573/history.csv")
    checks_by_group=[]
    for i in [574,575,576,577]:
        summary=[];rows=[]
        for k,a in panels.items():
            z=predict(a,i)
            z["gap"]=a.loc[z.origin,"gap" if i<576 else "slope"].values
            r,h=analysis(z,i,k);summary.append(r);checks_by_group+=h;rows.append(z.assign(asset=k))
        v=pd.DataFrame(summary)
        out(v,f"r{i}/scores.csv")
        out(pd.concat(rows,ignore_index=True),f".local/term{i}.csv")
        print(i,v[["id","n","separated","S_gain","C_gain","phases","outcome"]].round(4).to_string(index=False),flush=True)
    out(pd.DataFrame(checks_by_group),"r578/contributions.csv")
if __name__=="__main__":main()

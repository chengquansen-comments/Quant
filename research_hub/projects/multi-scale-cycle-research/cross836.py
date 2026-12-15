"""CN-PRICE-ASSETS 1.0. Align independent market calendars before conditioning on survey direction."""
from weekly541 import assets,pd,np,out
import exchange_calendars as xc
cut=pd.Timestamp("2025-09-04 20:00",tz="UTC")
def schedule():
    dates=pd.read_csv("r797/clock.csv").query("kind=='PPI' and usable").set_index("month")
    price=pd.read_csv("r790/clock.csv").query("kind=='PPI'").set_index("month")
    signals=pd.read_csv("r798/signs.csv").set_index("month")
    assert len(dates)==45 and dates.index.equals(signals.index)
    def utc(a):return pd.to_datetime(a).dt.tz_localize("Asia/Shanghai").dt.tz_convert("UTC")
    d=pd.DataFrame(dict(opened=utc(dates.signal),end=utc(dates["first"]),published=utc(price.loc[dates.index,"stamp"]),
          sign=np.sign(signals.output).astype(int),output=signals.output,days=dates.days))
    assert d.opened.lt(d.end).all() and d.end.lt(d.published).all() and d.opened.is_monotonic_increasing
    assert d.opened.iloc[1:].gt(d.published.shift().iloc[1:]).all()
    cpi=pd.read_csv("r790/clock.csv").query("kind=='CPI'").set_index("month")
    d["cpi"]=utc(cpi.loc[dates.index,"stamp"])
    assert d.cpi.eq(d.published).all()
    out(d.reset_index(),"r830/clock.csv")
    return d
def paths(k,x,s,crypto,cal):
    # Build complete expected calendar through the event horizon BEFORE joining the price archive.
    if crypto:
        ix=pd.date_range(x.index[0],"2027-01-31")
        inst=ix.tz_localize("UTC")+pd.Timedelta(hours=20)
    else:
        sched=cal.schedule.loc["2016-10-01":"2027-01-29"]
        ix=sched.index.tz_localize(None)
        inst=pd.DatetimeIndex(sched.close)
    assert x.index.isin(ix).all()
    px=x.reindex(ix).to_numpy()
    basket=k in ["ALT","BTC_ALT"]
    rows=[]
    def valid(i,j):
        return 0<=i<j<len(ix) and np.isfinite(px[i:j+1]).all() and not (basket and inst[i]<cut<=inst[j])
    for m,v in s.iterrows():
        a=inst.searchsorted(v.opened,side="right")
        b=inst.searchsorted(v.end)-1
        after=inst.searchsorted(v.published,side="right")
        n=b-a
        phase=("two" if inst[a]<cut else "three") if crypto else "US"
        if n<=0:reason="too_short"
        elif b>ix.get_loc(x.index[-1]):reason="archive_end"
        elif basket and inst[a]<cut<=inst[b]:reason="basket_change"
        elif not valid(a,b):reason="missing"
        else:reason="complete"
        r=dict(month=m,asset=k,phase=phase,sign=v.sign,start=inst[a],last=inst[b],daily_changes=n,status=reason)
        if reason=="complete":
            assert v.opened<inst[a]<inst[b]<v.end
            r["ret"]=100*(px[b]-px[a])
            r["risk"]=100*np.sqrt(np.mean(np.diff(px[a:b+1])**2))
            prev=inst.searchsorted(v.opened)-1
            if valid(prev-n,prev):
                r["before"]=100*(px[prev]-px[prev-n])
                r["prior_risk"]=100*np.sqrt(np.mean(np.diff(px[prev-n:prev+1])**2))
            gate=inst.searchsorted(v.opened-pd.Timedelta(days=2))-1
            start=inst.searchsorted(cut) if basket and inst[a]>=cut else 0
            if gate>start:
                end=gate+1
                d=np.diff(px[start:end])
                d=d[np.isfinite(d)]
                r["history"]=len(d)
                if len(d)>=120:
                    r["expected"]=100*n*d.mean()
                    r["excess"]=r["ret"]-r["expected"]
            # One close before and one close after the actual release bracket its timestamp.
            if valid(after-1,after):
                r.update(around=100*(px[after]-px[after-1]),from_close=inst[after-1],after_close=inst[after])
                if valid(b,after-1):r["gap"]=100*(px[after-1]-px[b])
                elif b==after-1:r["gap"]=0.
                if valid(after,after+n):r["later"]=100*(px[after+n]-px[after])
        rows.append(r)
    return pd.DataFrame(rows)
def samples(z):
    p=z[z.status=="complete"]
    # Pool the invariant legs only, and never identify both baskets as one regime.
    all_crypto=p[p.asset.isin(["BTC","ETH","ETH_BTC"])].assign(phase="all")
    return pd.concat([p,all_crypto],ignore_index=True)
def summarize(p):
    raw=[];errors=[];later=[]
    for (k,phase,side),g in p.groupby(["asset","phase","sign"]):
        d=g.ret;known=g.dropna(subset=["before","prior_risk"])
        t=g.dropna(subset=["excess"])
        tag=dict(asset=k,regime=phase,side=side)
        raw.append(dict(**tag,n=len(g),years=g.month.str[:4].nunique(),up=(d>0).sum(),mean=d.mean(),median=d.median(),
             trim=d.drop(d.nlargest(2).index).mean(),matched=len(known),before=known.before.mean(),
             diff=(known.ret-known.before).mean(),median_risk=known.risk.median(),
             risk_delta=(known.risk-known.prior_risk).median()))
        e=t.excess
        errors.append(dict(**tag,n=len(t),higher=(e>0).sum(),median=e.median(),avg=e.mean(),trim=e.drop(e.nlargest(2).index).mean()))
        both=g.dropna(subset=["before","gap","around","later"])
        later.append(dict(**tag,n=len(both),past=both.before.mean(),pre=both.ret.mean(),gap=both.gap.mean(),
                   event=both.around.mean(),post=both.later.mean(),around_up=(both.around>0).sum(),
                   post_up=(both.later>0).sum()))
    out(pd.DataFrame(raw),"r833/returns.csv")
    out(pd.DataFrame(errors),"r834/controls.csv")
    out(pd.DataFrame(later),"r836/phases.csv")
def alternative(s):
    q=pd.read_csv("r799/predictions.csv").query("k=='PPI'").set_index("month")
    rows=[]
    for k in ["Sx","Cx","S","C"]:
        d=s.loc[q.index,"sign"]
        estimates=np.sign(q[k])
        rows.append(dict(model=k,n=len(d),agree=(estimates==d).sum(),opposite=(estimates*d<0).sum(),
                         flat=(estimates==0).sum(),first=q.index[0],last=q.index[-1]))
    out(pd.DataFrame(rows),"r835/overlap.csv")
def run():
    s=schedule()
    coins,etfs=assets()
    cal=xc.get_calendar("XNYS")
    z=[]
    for i,group in [(831,coins),(832,etfs)]:
        panel=pd.concat([paths(k,x,s,i==831,cal) for k,x in group.items()],ignore_index=True)
        assert len(panel)==len(group)*len(s)
        out(panel,f"r{i}/prices.csv")
        out(panel.groupby(["asset","status"]).size().rename("n").reset_index(),f"r{i}/support.csv")
        z.append(panel)
    summarize(samples(pd.concat(z,ignore_index=True)));alternative(s)
if __name__=="__main__":run()

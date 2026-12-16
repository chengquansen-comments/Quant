"""CALENDAR-RISK 1.0. Matched weekdays and distinct outcomes are historical comparisons only."""
from daily1263 import pd,np,out,keys,markets
from predict956 import nonoverlap
def run():
    d=pd.read_csv("r1262/paths.csv.gz",parse_dates=["day","origin","end","mature"])
    dates=next(x for k,x in markets() if k=="Market").index
    record=[];summary=[];match=[];annual=[]
    for h,g in d.groupby("h"):
        target=g[g.qualified]
        controls=g[~g.cfnai]
        index=[]
        for e in target.itertuples():
            previous=controls[(controls.day<e.day)&controls.dow.eq(e.dow)].tail(3)
            if len(previous)<3:continue
            for c in previous.itertuples():
                match.append(dict(h=h,announcement=e.day,other=c.day,days=(e.day-c.day).days,overlap=c.end>e.origin,
                       known=c.mature<e.origin,report=e.truth,reference=c.truth))
            index.extend(previous.index)
        paired=g.loc[index].copy()
        for label,w in [("report",target),("peers",paired),("other",controls),("no_news",controls[~controls.other]),
               ("other_news",controls[controls.other]),("all",g)]:
            v=w.sort_values("origin").reset_index(drop=True)
            i=dates.get_indexer(v.origin);j=dates.get_indexer(v.end)
            assert min(i)>=0 and (j>i).all()
            distinct=nonoverlap(v)
            hist=np.zeros(len(dates)+1)
            np.add.at(hist,i+1,1);np.add.at(hist,j+1,-1)
            freq=hist.cumsum()
            unit=np.divide(1.,freq,out=np.zeros_like(freq),where=freq>0)
            acc=np.cumsum(unit)
            weights=acc[j]-acc[i]
            assert abs(weights.sum()-sum(freq>0))<1e-6
            unique=v.day.nunique();recent=v.day.dt.year>2021
            clean=recent|(v.mature.dt.year<2020)
            info=dict(h=h,scope=label,n=len(v),distinct=int(distinct.sum()),unique=unique,effective_days=int((freq>0).sum()))
            for version in ["prior","close"]:
                raw=(v[version]-v.truth)**2
                for name in keys:
                    x=v[name+"_"+version]
                    loss=(x-v.truth)**2
                    slope=(v[name+"_slope_"+version]-v.truth)**2
                    record.append(dict(**info,vintage=version,history=name,mse=loss.mean(),raw=raw.mean(),gain=1-loss.mean()/raw.mean(),
                         delta=(x-v[version]).mean(),mae=abs(x-v.truth).mean(),slope=slope.mean(),vs_slope=1-loss.mean()/slope.mean(),
                         clean=1-loss[clean].mean()/raw[clean].mean(),separate=1-loss[distinct].mean()/raw[distinct].mean(),
                         adjusted=1-(loss*weights).sum()/(raw*weights).sum()))
                    if version=="prior" and name=="daily":
                        for year,positions in v.groupby(v.day.dt.year).groups.items():
                            annual.append(dict(**info,year=year,events=len(positions),
                                   delta=(raw.loc[positions]-loss.loc[positions]).sum(),den=raw.loc[positions].sum()))
                diff=(v["reports_"+version]-v.truth)**2
                ordinary=(v["daily_"+version]-v.truth)**2
                summary.append(dict(**info,vintage=version,special=1-diff.mean()/ordinary.mean(),
                       separate=1-diff[distinct].mean()/ordinary[distinct].mean(),clean=1-diff[clean].mean()/ordinary[clean].mean(),
                       adjusted=1-(diff*weights).sum()/(ordinary*weights).sum()))
    out(pd.DataFrame(match),"r1264/matches.csv");out(pd.DataFrame(annual),"r1264/year.csv")
    out(pd.DataFrame(record),"r1265/conditions.csv")
    out(pd.DataFrame(summary),"r1266/when.csv")
if __name__=="__main__":run()

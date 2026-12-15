"""US-DATING 1.0. Ex-post benchmarking of rare business-cycle dates."""
from get558 import root
from getspf426 import root as assets_dir
from get526 import cache
from turn422 import out,pd,np,hashlib,json,Path
from update import put,read
from sequence518 import confirm
from long436 import assets
from get498 import p,zipfile,io
from yoy490 import table
import re,html,openpyxl
last=pd.Period("2026-11",freq="M")
first=pd.Period("1960-01",freq="M")
periods=pd.period_range(first,last,freq="M")
def span(a,b):return a.ordinal-b.ordinal
def data(k):
    f=cache(k) if k in ["AAA","BAA"] else root/(k+".csv")
    s=pd.read_csv(f,index_col=0,parse_dates=[0])[k]
    s.index=s.index.to_period("M")
    assert s.index.is_unique and s.index.is_monotonic_increasing
    return s
def checks():
    files=[root/k for k in ["GS10.csv","TB3MS.csv","SAHMREALTIME.csv","SAHMCURRENT.csv","USREC.csv","FEDFUNDS.csv",
             "turns.xlsx","announcements.html","nber.html"]]+[assets_dir/"rucQvMd.xlsx",assets_dir/"Mean_RECESS_Level.xlsx",p,cache("AAA"),cache("BAA")]
    meta={s.name:hashlib.sha256(s.read_bytes()).hexdigest() for s in files}
    q=Path("r558/inputs.json");q.parent.mkdir(exist_ok=True)
    if q.exists():assert read(q)==meta
    else:put(q,meta)
def chronology():
    s=list(openpyxl.load_workbook(root/"turns.xlsx",data_only=True,read_only=True).active.values)
    a=(root/"announcements.html").read_text(encoding="utf8")
    t=re.sub(r"\s+"," ",html.unescape(re.sub("<[^>]*>"," ",a)))
    announced={}
    for d,q,which in re.findall(r"([A-Z][a-z]+ \d{1,2}, \d{4}) (?:Announcement|Determination) of (?:the )?([A-Z][a-z]+ \d{4}) (?:business cycle )?(peak|trough)",t,flags=re.I):
        announced[pd.Period(pd.Timestamp(q),freq="M")]=pd.Timestamp(d)
    cycles=[]
    for line in s:
        if not isinstance(line[4],(int,float)) or line[4]<1924:continue
        peak,trough=[pd.Period("1800-01",freq="M")+int(n)-1 for n in line[4:6]]
        if peak<first:continue
        assert span(trough,peak)==line[6]
        row=dict(peak=peak,first=peak+1,trough=trough,recovery=trough+1,length=line[6])
        for k,d in [("peak",peak),("trough",trough)]:
            if d in announced:
                row[k+"_announcement"]=announced[d].date()
                row[k+"_delay"]=span(announced[d].to_period("M"),d)
        cycles.append(row)
    assert len(cycles)==9 and sum("peak_delay" in r for r in cycles)==6
    status=pd.Series(0,index=periods)
    for r in cycles:status.loc[r["first"]:r["trough"]]=1
    assert np.array_equal(status,data("USREC").reindex(periods))
    out(pd.DataFrame(cycles),"r558/dates.csv")
    return cycles
def triggers(x,level):
    return x.index[x.ge(level)&x.shift().lt(level)].tolist()
def unemployment():
    ruc=pd.read_excel(assets_dir/"rucQvMd.xlsx",index_col=0)
    ruc.index=pd.PeriodIndex(ruc.index.str.replace(":","-"),freq="M")
    q=pd.period_range("1965Q4","2026Q4",freq="Q")
    assert list(ruc)==["RUC"+str(t)[2:] for t in q]
    ruc.columns=q
    rt=data("SAHMREALTIME");rev=data("SAHMCURRENT")
    rows=[]
    for v in q[:-1]:
        t=(v-1).asfreq("M")
        raw=ruc.loc[t-14:t,v]
        if len(raw)<15 or raw.isna().any():continue
        sm=raw.rolling(3).mean()
        val=round(sm.iloc[-1]-sm.iloc[-13:-1].min(),2)
        rows.append(dict(version=v,through=t,same=val,realtime=rt.get(t),current=rev.get(t)))
    out(pd.DataFrame(rows),"r559/vintage.csv")
    out(pd.DataFrame([dict(month=t,realtime=rt[t],current=rev.get(t),known=t+1)
         for t in rt.index if t+1<=last and np.isfinite(rt[t]) and (rt[t]>=.5)!=(rev.get(t)>=.5)]),"r559/crossings.csv")
    return {name:[t+1 for t in triggers(d,.5) if first<=t+1<=last] for name,d in [("sahm",rt),("revised",rev)]}
def finance():
    # Long start permits initialization before 1960. Take the old observation forward by two months.
    idx=pd.period_range("1954-09",last,freq="M")
    d=pd.DataFrame(index=idx)
    d["M"]=data("FEDFUNDS").diff(3).shift(2).round(8)
    d["C"]=(data("BAA")-data("AAA")).diff(3).shift(2).round(8)
    st,e=confirm(d,dict(M=.1,C=.1))
    result={k:[idx[t] for t in e[k] if idx[t]>=first] for k in e}
    slope=(data("GS10")-data("TB3MS")).shift(2).reindex(idx)
    entered=slope.lt(0)&slope.shift().lt(0)&slope.shift(2).ge(0)
    result["inversion"]=idx[entered&(idx>=first)].to_list()
    out(pd.DataFrame([dict(key=k,known=t,observed=t-2) for k in result for t in result[k]]),"r560/episodes.csv")
    return result
def anxiety(cycles):
    z=pd.read_excel(assets_dir/"Mean_RECESS_Level.xlsx")
    z.index=pd.PeriodIndex.from_fields(year=z.YEAR,quarter=z.QUARTER,freq="Q")
    s=z.RECESS2.loc[:"2026Q3"]/100
    rows=[]
    for c in cycles:
        t=c["first"].asfreq("Q")
        for i in range(1,5):
            if t-i not in s.index:continue
            rows.append(dict(first=c["first"],quarters_before=i,survey=t-i,forecast_for=t-i+1,probability=s[t-i]))
    out(pd.DataFrame(rows),"r561/history.csv")
    return [t.asfreq("M") for t in triggers(s,.5)]
def timing(dates,markers,path):
    rows=[];es=[];summary=[]
    for name,(signals,begin,stop) in markers.items():
        for start in dates:
            if start<begin or start>stop:continue
            ahead=[t for t in signals if 1<=span(start,t)<=12]
            far=[t for t in signals if 13<=span(start,t)<=24]
            during=[t for t in signals if 0<=span(t,start)<=6]
            row=dict(signal=name,start=start,eligible12=start-12>=begin,eligible24=start-24>=begin,
                 eligible_after=start+6<=stop,near=" ".join(map(str,ahead)),far=" ".join(map(str,far)),late=" ".join(map(str,during)),
                 hit12=bool(ahead),hit_far=bool(far),hit_after=bool(during))
            rows.append(row)
        used=set()
        for t in signals:
            future=[d for d in dates if d>t and d<=t+24]
            target=min(future) if future else None
            status="seen" if target else ("pending" if t+24>last else "no_target")
            es.append(dict(signal=name,known=t,next=target,lead=span(target,t) if target else None,
                 repeated=bool(target and target in used),status=status))
            if target:used.add(target)
        a=[r for r in rows if r["signal"]==name]
        b=[r for r in es if r["signal"]==name]
        summary.append(dict(signal=name,n=len(b),n12=sum(r["eligible12"] for r in a),n24=sum(r["eligible24"] for r in a),
            n_after=sum(r["eligible_after"] for r in a),
            ahead=sum(r["hit12"] and r["eligible12"] for r in a),far=sum(r["hit_far"] and r["eligible24"] for r in a),
            after=sum(r["hit_after"] and r["eligible_after"] for r in a),unique_targets=len(used),
            repeated=sum(r["repeated"] for r in b),no_target=sum(r["status"]=="no_target" for r in b),
            pending=sum(r["status"]=="pending" for r in b)))
    out(pd.DataFrame(rows),path+"/cycles.csv");out(pd.DataFrame(es),path+"/signals.csv")
    out(pd.DataFrame(summary),path+"/summary.csv")
    print(pd.DataFrame(summary).to_string(index=False))
def carry(cycles):
    z=pd.read_csv(".local/r457.csv")
    z=z[(z.axis=="g")&(z.h==2)]
    rows=[]
    for r in cycles:
        for j in [1,2,3,4]:
            q=r["first"].asfreq("Q")-j
            g=z[z.origin==str(q)]
            if len(g):rows.append(dict(first=r["first"],q=q,quarters_before=j,sign=g.sign.iat[0],score=g.S.iat[0],event=g.y.iat[0]))
    out(pd.DataFrame(rows),"r563/observations.csv")
def market(markers):
    s=assets()[["market","Chips","Banks","Oil","Gold"]]*100
    with zipfile.ZipFile(p) as z:lines=z.read(z.namelist()[0]).decode("latin1").splitlines()
    d=pd.read_csv(io.StringIO("\n".join(lines[4:-2])),index_col=0)
    d.index=pd.to_datetime(d.index.astype(str),format="%Y%m%d")
    x=100*np.log1p((d["Mkt-RF"]+d.RF)/100)
    rows=[]
    for k,(signals,_,_) in markers.items():
        for h in [3,12]:
            last_end=None
            for t in signals:
                if t-2<s.index.min() or t+h>s.index.max():continue
                y=s.loc[t+1:t+h]
                assert len(y)==h and y.notna().all().all()
                shared=last_end is not None and t<last_end
                if not shared:last_end=t+h
                r=x[(x.index.to_period("M")>t)&(x.index.to_period("M")<=t+h)]
                rows.append(dict(signal=k,h=h,start=t,overlaps_kept=shared,rms=np.sqrt(r.pow(2).mean()),
                                prior_market=s.market.loc[t-2:t].sum(),**y.sum().to_dict()))
    a=pd.DataFrame(rows)
    out(a,"r564/returns.csv")
    out(a.groupby(["signal","h"]).agg(n=("market","size"),overlap=("overlaps_kept","sum"),median=("market","median"),
        negative=("market",lambda v:(v<0).sum()),before=("prior_market","median"),rms=("rms","median")).reset_index(),"r564/summary.csv")
def main():
    checks()
    cycles=chronology();u=unemployment();d=finance()
    signals={k:(v,first,last) for k,v in u.items()}
    for k in ["inversion","C+","M-"]:signals[k]=(d[k],first,last)
    signals["SPF50"]=(anxiety(cycles),pd.Period("1968-12"),pd.Period("2026-09"))
    timing([r["first"] for r in cycles],signals,"r562")
    carry(cycles)
    market(signals)
    a,meta=table("ipt")
    assert meta==read("r485/inputs.json")["ipt"]
    v=a.recent.shift(1).to_frame("I")
    _,e=confirm(v,{"I":0})
    timing([r["recovery"] for r in cycles],{"credit_narrow":(d["C-"],first,last),
        "production_up":(v.index[e["I+"]].tolist(),pd.Period("1962-12"),last)},"r565")
if __name__=="__main__":main()

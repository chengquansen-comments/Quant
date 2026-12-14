from sync210 import ROOT,markets,prices,pd,np,Path,write,B,connect,json,gzip,ridge,paired
from update import put
import subprocess
freeze="9f42ee0e472a4f36faf8a7849877765ea25f4b70"
for file in ["freeze211.md","design209.md","sync210.py","r209/inputs.json","calendar28.py","validate30.py"]:
    assert subprocess.check_output(["git","show",freeze+":./"+file]).replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
def anomalies():
    rows=[]
    for path in json.loads((ROOT/"manifest.json").read_bytes())["files"]:
        d=json.loads(gzip.decompress(Path(path).read_bytes()))
        for page in d["pages"]:
            for k,items in page["bars"].items():
                rows.extend((k,m["t"],m["c"]) for m in items)
    a=pd.DataFrame(rows,columns=["symbol","time","close"]).drop_duplicates()
    t=pd.to_datetime(a.time,utc=True).dt.tz_convert("America/New_York")
    a["day"]=t.dt.tz_localize(None).dt.normalize()
    u=a[t.dt.hour.eq(15)&t.dt.minute.eq(30)].pivot(index="day",columns="symbol",values="close")
    db=connect("bars")
    b=db.sql("""select symbol,session,close from bars where source='alpaca' and market='us_equity' and interval='1d'
        and adjustment='split' and symbol in ('SOXS','SOXL','SPY') and quality='PASS' order by session,symbol,available_at""").df()
    b.index=pd.to_datetime(b.session)
    c=b.drop_duplicates(["session","symbol"]).pivot(columns="symbol",values="close")
    x=(u/c).dropna(how="all")-1
    out=[]
    for k in x:
        day=x[k].abs().idxmax()
        out.append(dict(asset=k,day=day.date(),difference=x[k][day],next_session=c.index[c.index.get_loc(day)+1].date()))
    write(pd.DataFrame(out),"r211/extremes.csv")
    return pd.DatetimeIndex([r["next_session"] for r in out]).unique()
def replay(f):
    s=["down","g"]
    c=B+["g","abs_g","g2"]
    a=f.assign(y=f.remaining,end=f.end_remaining).dropna(subset=c+["market","bull","remaining"])
    rows=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["y","end"]].copy()
        z["U"]=tr.y.mean()
        z["zero"]=0.
        z["last_train_end"]=tr.end.max()
        z["gap"]=ridge(tr,g,["g"])
        for b,cols in [("S",s),("C",c)]:
            for tag,extra in [("own",[]),("",["market"]),("plus",["market","bull"])]:
                z[b+tag]=ridge(tr,g,cols+extra)
        rows.append(z)
    return pd.concat(rows)
def test(z,dates):
    a=z.drop(columns=["end","y","last_train_end"]).sub(z.y,axis=0).pow(2)
    annual=a.groupby(a.index.year).sum()
    out=dict(freeze=freeze,n=len(z),first=z.index[0].date().isoformat(),last=z.index[-1].date().isoformat(),
             tests={},mse=a.mean().to_dict(),anomalous=int(a.index.isin(dates).sum()))
    failed=["failed_discovery"]
    for b in ["S","C"]:
        x=b+"plus"
        def gain(t):
            return 1-t[x]/t[b]
        p=paired(a[b],a[x])
        r=dict(skill=gain(a.sum()),annual=gain(annual).to_dict(),min_year=gain(annual.rsub(a.sum(),axis=1)).min(),
            no_outliers=gain(a[~a.index.isin(dates)].sum()),no_top3=gain(a.drop(z.y.abs().nlargest(3).index).sum()),bootstrap=p)
        for key,ok in dict(gain=r["skill"]>=.01,years=min(r["annual"].values())>0,min_year=r["min_year"]>0,
            omit2=p["omit2"]>0,trim=r["no_top3"]>0,own=a[x].sum()<a[b+"own"].sum(),
            p28=p["28"]["adjusted"]<=.05,p84=p["84"]["adjusted"]<=.05).items():
            if not ok:
                failed.append(b+"."+key)
        out["tests"][b]=r
    if a.Cplus.sum()>=a.drop(columns=["Splus","Cplus"]).sum().min():
        failed.append("C.opponents")
    out.update(status="BLOCKED" if len(a)<500 or len(annual)<3 else "REJECTED",failed=failed)
    return out
if __name__=="__main__":
    Path("r211").mkdir(exist_ok=True)
    f=markets()
    dates=anomalies()
    z=replay(f)
    early=z[z.end<"2023"]
    ref=pd.read_csv(".local/r210-remaining.csv",index_col="day",parse_dates=[0])
    assert early.index.equals(ref.index)
    cols=early.columns.difference(["end","last_train_end"])
    assert np.allclose(early[cols],ref[cols],atol=1e-12,rtol=0)
    w=z.loc["2023":]
    w.to_csv(".local/r211.csv",lineterminator="\n")
    out=test(w,dates)
    out["early_no_outliers"]={k:v["no_outliers"] for k,v in test(early,dates)["tests"].items()}
    put("r211/results.json",out)
    print(out["n"],out["failed"],out["early_no_outliers"])
    print([(k,v["skill"],v["no_outliers"],v["no_top3"],v["bootstrap"]["28"]["adjusted"]) for k,v in out["tests"].items()])

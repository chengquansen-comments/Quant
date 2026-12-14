from minute173 import pd,np,Path,write,zipfile,archive,hashlib,io
from morning101 import inputs,fit,ridge,evaluate,B
from sip67 import HALF
from screen import prices

def cross(k,prior,current):
    parts=[]
    pages=pd.read_csv("r173/pages.csv")
    for row in pages[pages.symbol==k].itertuples():
        p=archive(k,row.month)
        b=p.read_bytes()
        assert hashlib.sha256(b).hexdigest()==row.sha
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            v=z.read(z.namelist()[0])
        a=pd.read_csv(io.BytesIO(v),header=None,skiprows=int(v.startswith(b"open_time")),usecols=[0,4,6])
        assert a[6].sub(a[0]).eq(59999).all() and a[0].mod(60000).eq(0).all()
        a.index=pd.to_datetime(a[0],unit="ms",utc=True)
        parts.append(a[4])
    a=pd.concat(parts)
    a=a[~a.index.duplicated(keep=False)].sort_index()
    ix=pd.date_range(a.index[0],current.max(),freq="min")
    c=a.reindex(ix)
    missing=c.isna()|c.le(0)|~np.isfinite(c)
    total=np.r_[0,missing.to_numpy().cumsum()]
    def change(x,y):
        i=ix.get_indexer(x)
        j=ix.get_indexer(y)
        ok=(i>=0)&(j>i)&(total[j+1]==total[i])
        return np.where(ok,np.log(c.reindex(y).values/c.reindex(x).values),np.nan)
    day=current.normalize()-pd.Timedelta(minutes=1)
    return change(prior,current),change(day-pd.Timedelta(days=1),day)
def dataset():
    clock=prices["SOXS"].index
    us=clock[(clock>="2020-01-03")&(clock<="2026-10-21")]
    before=clock[clock.get_indexer(us)-1]
    x=before+pd.Timedelta(hours=15,minutes=59)
    y=us+pd.Timedelta(hours=9,minutes=14)
    t1=x.tz_localize("America/New_York").tz_convert("UTC")
    t2=y.tz_localize("America/New_York").tz_convert("UTC")
    assert t1.hour.isin([19,20]).all() and t2.hour.isin([13,14]).all()
    z=pd.DataFrame(dict(prior=before,hours=(t2-t1).total_seconds()/3600,short=before.isin(HALF)),index=us)
    for k in ["BTC","ETH"]:
        z[k],z[k+"day"]=cross(k+"USDT",t1,t2)
    z["avg"]=(z.BTC+z.ETH)/2
    z["relative"]=z.BTC-z.ETH
    z["whole"]=(z.BTCday+z.ETHday)/2
    f=inputs()
    z=z.join(f)
    z["g2"]=z.g**2
    ok=z[~z.short].dropna(subset=["g","avg","whole"]+B)
    rows=[]
    for yr,g in z.groupby(z.index.year):
        v=ok.loc[ok.index.year==yr]
        rows.append(dict(year=yr,possible=len(g),short=g.short.sum(),missing_mark=g.avg.isna().sum(),
            missing_day=g.whole.isna().sum(),valid=len(v),min_hours=v.hours.min(),max_hours=v.hours.max(),corr_g=v.avg.corr(v.g)))
    write(pd.DataFrame(rows),"r176/coverage.csv")
    return ok
def run(f,k):
    s=["down","g"]
    c=B+["g","abs_g","g2"]
    a=f.assign(y=f[k],end=f["end_"+k]).dropna(subset=c+["avg","relative","whole","end",k])
    a=a[a.end<"2025"]
    rows=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["end","y","g"]].copy()
        z["n_train"]=len(tr)
        z["last_label"]=tr.end.max()
        z["U"]=tr.y.mean()
        if k=="remaining":
            z["zero"]=0.
        models={"gap":["g"]}
        for name,cols in [("S",s),("C",c)]:
            for suffix,extra in [("",[]),("plus",["avg"]),("n",["relative"]),("day",["whole"])]:
                models[name+suffix]=cols+extra
        for name,v in models.items():
            z[name]=ridge(tr,g,v) if k=="remaining" else fit(tr[v].values,tr.y.values,g[v].values)
        rows.append(z)
    return pd.concat(rows)
if __name__=="__main__":
    for folder in ["r176","r177"]:
        Path(folder).mkdir(exist_ok=True)
    f=dataset()
    rows=[]
    for k in ("risk","remaining"):
        z=run(f,k)
        z.to_csv(".local/r177-"+k+".csv",lineterminator="\n")
        # R101 also checks S vs the control. Report this additional comparison separately.
        row=evaluate(z,k)
        control_cols=["U","gap","S","C","Cn","Cday"]+(["zero"] if k=="remaining" else [])
        good=row["Cplus"]<min(row[name] for name in control_cols)
        for b in ["S","C"]:
            gains=[r for key,r in row.items() if key.startswith(b+"20")]
            good=good and row[b+"_gain"]>=.01 and sum(r>0 for r in gains)>len(gains)/2 and min(row[b+"_min_year"],row[b+"_omit2"])>0
            if k=="remaining":
                good=good and row[b+"_trim"]>0
        enough=len(gains)>=3 and (k=="remaining" or (row["separated"]>=100 and row["separated_events"]>=30))
        row.update(pass_screen=bool(enough and good),outcome="BLOCKED" if not enough else ("EXPLORATORY" if good else "REJECTED"))
        rows.append(row)
    a=pd.DataFrame(rows).rename(columns={"Sn":"S_relative","Cn":"C_relative"})
    write(a,"r177/scores.csv")
    print(a[["id","n","C_gain","S_gain","C_min_year","C_omit2","outcome"]].to_string(index=False))

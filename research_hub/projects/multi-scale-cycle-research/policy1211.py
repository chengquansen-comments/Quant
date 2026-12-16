"""POLICY-AREAS 1.0. Daily official implementation dates. Do not confuse with communication timestamps."""
from get622 import root
from turn422 import pd,np,hashlib,json,Path,out
import zipfile,csv,io,re
start=pd.Timestamp("2000-01-01")
last=pd.Timestamp("2026-09-16")
zones=["US","GB","XM"]
def official():
    d=pd.read_csv("policy1210.csv",parse_dates=["effective"])
    us=pd.read_csv("r690/actions.csv",parse_dates=["date","effective"])
    replace=pd.read_csv("effective1210.csv",parse_dates=["announced","prior_series","effective"])
    for v in replace.itertuples():
        idx=us.date.eq(v.announced)
        assert idx.sum()==1 and us.loc[idx,"effective"].iloc[0]==v.prior_series
        us.loc[idx,"effective"]=v.effective
    assert (us.effective>=us.date).all()
    x=pd.concat([d.assign(announce=pd.NaT),us.rename(columns={"date":"announce","midpoint":"rate"}).assign(zone="US")[["effective","announce","rate","zone"]]],ignore_index=True)
    x=x.sort_values(["zone","effective"])
    assert not x.duplicated(["zone","effective"]).any()
    x["delta"]=x.groupby("zone").rate.diff().round(6)
    x["side"]=np.sign(x.delta)
    x["active"]=x.effective.between(start,last)
    return x
def actions(x):
    a=x[x.delta.notna()&x.side.ne(0)].copy()
    a["prior"]=a.groupby("zone").side.shift()
    a["turn"]=a.prior*a.side<0
    a["run"]=a.groupby("zone").turn.cumsum()
    return a
def bis():
    path=root/"WS_CBPOL.zip"
    digest=json.loads(Path("r622/inputs.json").read_text())["WS_CBPOL"]["sha256"]
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
    with zipfile.ZipFile(path) as z:
        rows=csv.reader(io.StringIO(z.read(z.namelist()[0]).decode("utf8")))
        cols=next(rows);s={}
        for r in rows:
            if r[0]=="D" and r[2] in zones:
                vals={pd.Timestamp(k):float(v) for k,v in zip(cols,r) if re.fullmatch(r"\d{4}-\d\d-\d\d",k) and v and "1999"<k[:4]<="2026"}
                s[r[2]]=pd.Series(vals).sort_index().loc[:last]
    return s
def run():
    x=official()
    out(x,"r1210/official.csv")
    a=actions(x)
    out(a[a.active],"r1210/moves.csv")
    out(a[a.active].groupby(["zone","side"]).agg(n=("effective","size"),switches=("turn","sum"),runs=("run","nunique"),
            first=("effective","min"),end=("effective","max")).reset_index(),"r1210/support.csv")
    series=bis()
    counts=[];diff=[]
    for k,y in series.items():
        missing=y[y.isna()].index
        y=y.dropna()
        v=x[x.zone==k].set_index("effective").rate
        full=v.reindex(y.index,method="ffill")
        change=full.diff().fillna(0).abs()>1.e-6
        bis_move=y.diff().fillna(0).abs()>1.e-6
        compare=pd.DataFrame(dict(official=full,bis=y,changed=change,bis_changed=bis_move))
        compare["same"]=(full-y).abs()<1e-6
        compare["period"]=np.where(compare.index<pd.Timestamp("2024-09-18"),"earlier","since_20240918")
        for part,g in compare.groupby("period"):
            counts.append(dict(zone=k,period=part,missing=int(sum((missing<pd.Timestamp("2024-09-18")) if part=="earlier" else (missing>=pd.Timestamp("2024-09-18")))),n=len(g),equal=g.same.sum(),first=g.index[0],end=g.index[-1],
                movement=g.changed.sum(),actual=g.bis_changed.sum(),joint=(g.changed&g.bis_changed).sum()))
        u=compare[change|bis_move].copy()
        u["zone"]=k
        diff.append(u.rename_axis("day").reset_index())
    out(pd.DataFrame(counts),"r1211/coverage.csv")
    out(pd.concat(diff,ignore_index=True),"r1211/actions.csv")
    govt=pd.read_csv("r691/monthly.csv",index_col="month").target
    verify=x[x.zone=="US"].set_index("announce").rate
    months=pd.period_range("2000-01","2026-08",freq="M")
    assert np.max(abs(verify.reindex(months.end_time,method="ffill").values-govt.loc[months.astype(str)].values))<1e-8
    print(pd.DataFrame(counts).to_string(index=False))
if __name__=="__main__":run()

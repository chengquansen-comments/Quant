"""US-YOY 1.0. Production and CPI from real-time monthly vintage triangles."""
from pathlib import Path
from get485 import root
from turn422 import out,pd,np,metrics,valid,hashlib,ridge,json
from update import put
from month437 import data
import openpyxl
def table(k):
    path=root/(k+"MvMd.xlsx")
    book=openpyxl.load_workbook(path,read_only=True,data_only=True)
    stream=book.active.values
    names=next(stream)
    dates=pd.period_range("1962-11" if k=="ipt" else "1998-11","2026-11",freq="M")
    assert list(names[1:])==[f"{k.upper()}{q.year%100:02d}M{q.month}" for q in dates]
    months=[];rows=[]
    for r in stream:
        months.append(str(r[0]).replace(":","-"))
        rows.append([float(n) if isinstance(n,(int,float)) else np.nan for n in r[1:]])
    book.close()
    ix=pd.PeriodIndex(months,freq="M")
    assert ix.equals(pd.period_range(ix.min(),ix.max(),freq="M"))
    levels=np.asarray(rows)
    assert np.nanmin(levels)>0
    pos=ix.get_indexer(dates-1)
    assert np.all(pos>=15)
    for j,t in enumerate(pos):assert np.isnan(levels[t+1:,j]).all()
    log=100*np.log(levels[pos[:,None]-np.arange(16),np.arange(len(pos))[:,None]])
    f=pd.DataFrame(log,index=dates,columns=range(1,17))
    p=root/(k+"_first_second_third.xlsx")
    g=pd.read_excel(p,sheet_name="DATA",skiprows=4)
    g.index=pd.PeriodIndex(g.Date.str.replace(":","-"),freq="M")
    growth=100*np.expm1((f[1]-f[2])*12/100)
    reference=g.First.reindex(dates-1).values
    diff=abs(growth-reference).dropna()
    meta=dict(source=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),first_file=p.name,
            first_sha=hashlib.sha256(p.read_bytes()).hexdigest(),start=str(dates[0]),last=str(dates[-1]),
            editions=len(dates),first_compared=len(diff),over_001=int((diff>.001).sum()),max_gap=float(diff.max()))
    v=f.dropna().reindex(dates)
    a=pd.DataFrame(index=dates)
    a["year"]=v[1]-v[13]
    a["delta"]=a.year-(v[4]-v[16])
    a["recent"]=v[1]-v[4]
    a["before"]=v[4]-v[7]
    a["B"]=v[9]-v[12]
    a["H"]=a.year/4-a.B
    a["last"]=a.recent-a.B
    a["mature"]=a.index+4
    # At t+4, observations t+3, t, t-9, t-12 are positions 1,4,13,16.
    a["N"]=a.recent.shift(-4)
    a["post_B"]=(v[13]-v[16]).shift(-4)
    a["change"]=a.N-a.post_B
    assert abs(a.change-a.delta.shift(-4)).dropna().max()<1e-10
    return a,meta
def trials(a,i):
    s=["delta"]
    c=s+["year","recent","before","B"]
    if i>=489:
        s=["recent"]
        c=s+["year","delta","ip","infl","u","slope"]
    cols=list(dict.fromkeys(s+c+(["m","c"] if i>=489 else [])+["B","H","last","N","change"]))
    b=a.dropna(subset=cols)
    x=b[cols].to_numpy(float)
    ids={k:[cols.index(t) for t in v] for k,v in [("S",s),("C",c)]}
    y=b.change.to_numpy()
    if i==487:y=(y>1e-10).astype(float)
    elif i>=489:y=b.N.to_numpy()
    rows=[]
    err=(b.change-b.H).to_numpy()
    for j,t in enumerate(b.index):
        n=b.index.searchsorted(t-4)
        if n<84:continue
        tr=y[:n]
        if i==487 and min(tr.sum(),n-tr.sum())<3:continue
        v=dict(origin=t,n_train=n,mature=t+4,last=b.index[n-1]+4,y=y[j],U=tr.mean(),H=b.H.iloc[j],
                  trend=b["last"].iloc[j],Z=0.)
        assert v["last"]<t and t+4<=pd.Period("2026-11")
        for name,subset in ids.items():
            value=ridge(x[:n,subset],tr,x[j,subset])
            v[name]=np.clip(value,.01,.99) if i==487 else value
            if i>=489:
                more=subset+[cols.index("m"),cols.index("c")]
                v[name+"x"]=ridge(x[:n,more],tr,x[j,more])
        if i==487:
            v["H"]=(((err[:n]+v["H"])>1e-10).sum()+.5)/(n+1)
            v["trend"]=int(v["trend"]>1e-10)
        if i<489:v["Sx"]=v["Cx"]=v["H"]
        if i==490:
            for k in ["S","C","Sx","Cx"]:v[k]-=b.B.iloc[j]
            v["y"]=b.change.iloc[j]
            v["U"]=b.change.iloc[:n].mean()
        rows.append(v)
    return pd.DataFrame(rows)
def score(z,k,i):
    passed=True
    support=len(z)>=120 and z.origin.dt.year.nunique()>=10
    if i==487:support=support and min(z.y.sum(),len(z)-z.y.sum())>=30
    r={}; phases=[]
    for p in ([2] if i==487 else [2,1]):
        stat=metrics(z,p)
        passed=passed and valid(stat)
        e=z[["Z","H","trend","S","C","Sx","Cx"]].sub(z.y,axis=0).abs().pow(p)
        if i in [486,490]:
            stat["Z"]=e.Z.mean()
            passed=passed and stat["Z"]>max(stat["Sx"],stat["Cx"])
        if i in [486,487]:stat["trend"]=e.trend.mean()
        if i==490:
            stat["H"]=e.H.mean()
            passed=passed and stat["H"]>max(stat["Sx"],stat["Cx"])
        for j in range(3):
            g=e[z.origin.array.asi8%3==j]
            gs=1-g.Sx.sum()/g.S.sum(); gc=1-g.Cx.sum()/g.C.sum()
            phases.append(dict(axis=k,phase=j,power=p,n=len(g),vs_S=gs,vs_C=gc))
            passed=passed and min(gs,gc)>0
        if p==2:r.update(stat)
        else:r.update({"mae_"+key:v for key,v in stat.items() if key not in ("first","final","years")})
    return dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=bool(passed and support),
                outcome="BLOCKED" if not support else "EXPLORATORY" if passed else "REJECTED",**r),phases
def main():
    panel=data().loc[:"2026-11",["ip","infl","u","slope","m","c"]]
    metadata={};series={};counts=[];summary=[]
    for k in ["ipt","pcpi","pcpix"]:
        a,metadata[k]=table(k)
        series[k]=a.join(panel)
        b=a.dropna()
        counts.append(dict(axis=k,complete=len(b),positive=(b.change>1e-10).sum(),negative=(b.change< -1e-10).sum(),
                      start=b.index.min(),end=b.index.max(),revision=(abs(b.post_B-b.B)>1e-10).sum()))
        for name,g in [("all",b),("since2000",b.loc["2000-01":]),("without2020",b[((b.index+4).year<2020)|(b.index.year>2021)])]:
            sign=lambda x:np.sign(x.round(10))
            summary.append(dict(axis=k,sample=name,n=len(g),annual_up=(sign(g.change)>0).sum(),
                   new_faster=(sign(g.N-g.recent)>0).sum(),discord=(sign(g.change)*sign(g.N-g.recent)<0).sum(),
                   revised_flip=(sign(g.change)*sign(g.N-g.B)<0).sum(),corr_N=g.change.corr(g.N),corr_B=g.change.corr(-g.B)))
    p=Path("r485/inputs.json")
    if p.exists():assert json.loads(p.read_bytes())==metadata
    out(pd.DataFrame(counts),"r485/support.csv")
    put(p,metadata)
    out(pd.DataFrame(summary),"r488/decomposition.csv")
    for i in (486,487,489,490):
        rows=[];panels=[];phases=[]
        for k,a in series.items():
            z=trials(a,i)
            r,s=score(z,k,i)
            rows.append(r);phases+=s;panels.append(z.assign(axis=k))
        result=pd.DataFrame(rows)
        out(result,f"r{i}/scores.csv")
        out(pd.DataFrame(phases),f"r{i}/phase.csv")
        out(pd.concat(panels,ignore_index=True),f".local/yoy{i}.csv")
        print(i,result[["id","n","S_gain","C_gain","C_trim","C_year","C_ex","outcome"]].round(4).to_string(index=False))
if __name__=="__main__":main()

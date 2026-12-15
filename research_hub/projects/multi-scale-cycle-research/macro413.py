"""US macro cycles v1. Offline files in .local; see design411.md."""
from survey189 import verified
from pathlib import Path
import pandas as pd
import numpy as np
import hashlib,json

root=Path(".local")
keys=["DFEDTARL","DFEDTARU","DRTSCILM","DRSDCILM"]
def write(df,name):
    df.to_csv(name,index=False,lineterminator="\n",float_format="%.12g")

def check():
    urls={k+"411.csv":"https://fred.stlouisfed.org/graph/fredgraph.csv?id="+k for k in keys}
    for k in ["routput_first_second_third","ROUTPUTQvQd"]:
        urls[k+".xlsx"]="https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/real-time-data/data-files/xlsx/"+k+".xlsx"
    urls.update({"effr59.json":"R59 NY Fed target ranges","../r188/vintages.csv":"R188 ALFRED registry"})
    record={k:dict(source=url,sha256=hashlib.sha256((root/k).read_bytes()).hexdigest()) for k,url in urls.items()}
    p=Path("r411/inputs.json")
    if p.exists():assert json.loads(p.read_bytes())==record
    else:p.write_text(json.dumps(record,indent=2)+"\n",encoding="utf8")

def rates():
    x=verified()
    x.index=x.index.to_period("Q")
    assert x.index.equals(pd.period_range("2010Q2","2026Q3",freq="Q"))
    def read(k):
        z=pd.read_csv(root/(k+"411.csv"),index_col=0,parse_dates=[0])[k]
        assert z.index.is_unique and z.index.is_monotonic_increasing
        return z
    lo,hi=map(read,keys[:2])
    assert lo.index.equals(pd.date_range("2008-12-16","2026-12-15")) and (hi-lo).eq(.25).all()
    n=pd.DataFrame(json.loads((root/"effr59.json").read_bytes())["refRates"])
    n.index=pd.to_datetime(n.effectiveDate)
    assert n.index.is_unique and len(n)==2149
    assert lo[n.index].eq(n.targetRateFrom).all() and hi[n.index].eq(n.targetRateTo).all()
    q=lo.groupby(lo.index.to_period("Q")).last()
    x["policy"]=q.diff()
    x["prior_policy"]=q.diff().shift()
    live={}
    for k,v in zip(keys[2:],["supply","demand"]):
        a=read(k)
        a.index=a.index.to_period("Q")
        assert a.loc[x.index].eq(x[v]).all() and a.index[-1]==pd.Period("2026Q4")
        live[v]=float(a.iloc[-1])
    live.update(target_low=float(lo.iloc[-1]),target_high=float(hi.iloc[-1]),as_of="2026-12-15",
                survey="October 2026 (mostly 2026Q3)",policy_qtd_pp=float(q.diff().iloc[-1]),scored=False)
    Path("r411/latest.json").write_text(json.dumps(live,indent=2)+"\n",encoding="utf8")
    rows=[]
    for clock in ["policy","prior_policy","short"]:
        for i in [-1,0,1]:
            for j in [-1,0,1]:
                f=np.sign(x[clock]).eq(i)&np.sign(x.supply).eq(j)
                g=x[f]
                rows.append(dict(rate=clock,sign=i,standards=j,n=len(g),years=g.index.year.nunique(),
                    runs=(f&~f.shift(fill_value=False)).sum(),strong=(g.demand>0).sum(),weak=(g.demand<0).sum(),
                    neutral=g.demand.eq(0).sum(),quarters=" ".join(map(str,g.index))))
    write(pd.DataFrame(rows),"r411/states.csv")
    write(x.reset_index(),"r411/clocks.csv")
    return x

def growth(x):
    z=pd.read_excel(root/"routput_first_second_third.xlsx",sheet_name="DATA",skiprows=4)
    z.index=pd.PeriodIndex(z.Date.str.replace(":",""),freq="Q")
    assert z.index.is_unique and z.index.max()==pd.Period("2026Q3")
    levels=pd.read_excel(root/"ROUTPUTQvQd.xlsx",index_col=0)
    levels.index=pd.PeriodIndex(levels.index.str.replace(":",""),freq="Q")
    info=[]
    for q in pd.period_range("2010Q1","2026Q3",freq="Q"):
        c=levels["ROUTPUT"+str(q+1)[2:]]
        # A mid-quarter edition is a timing diagnostic, not the source of first releases.
        v=100*((c[q]/c[q-1])**4-1)
        info.append(dict(quarter=q,first=z.First[q],mid_vintage=v,revised=z.Most_Recent[q]))
    write(pd.DataFrame(info),"r412/revisions.csv")
    assert set(z.loc["2010Q1":].index[z.loc["2010Q1":].First.isna()])=={pd.Period("2025Q3"),pd.Period("2025Q4")}
    x=x.copy()
    x["lag"]=z.First.shift(1)
    x["y"]=z.First.shift(-1)
    x["target"]=x.index+1
    x["mature"]=x.index+2
    x["eligible"]=x[["lag","y"]].notna().all(axis=1)&(x.mature<=pd.Period("2026Q3"))
    write(x.reset_index(),"r412/calendar.csv")
    a=x[x.eligible].copy()
    rows=[]
    for sample,g in [("full",a),("omit_2020",a[a.target.dt.year!=2020])]:
        for sign in [-1,0,1]:
            m=np.sign(g.supply)==sign
            b=g[m]
            rows.append(dict(sample=sample,sign=sign,n=len(b),years=b.target.dt.year.nunique(),
                spells=len(b.index.difference(b.index+1)),mean=b.y.mean(),median=b.y.median(),
                negative=(b.y<0).sum(),weak_demand=(b.demand<0).sum()))
    write(pd.DataFrame(rows),"r412/support.csv")
    return a

def score(x,mode):
    if mode=="clean":x=x[(x.target.dt.year!=2020)&((x.index-1).year!=2020)]
    cols=["lag","policy"]
    rows=[]
    for q,r in x.iterrows():
        tr=x[x.mature<q]
        if len(tr)<20:continue
        out=dict(mode=mode,origin=q,target=r.target,n=len(tr),last=tr.mature.max(),y=r.y,U=tr.y.mean(),hold=r.lag)
        for name,base in [("S",cols),("C",cols+["demand","short"])]:
            for plus in [False,True]:
                names=base+(["supply"] if plus else [])
                t=tr[names]
                mu=t.mean()
                sd=t.std(ddof=0)
                # A constant training column has zero penalized slope.
                sd=sd.mask(sd.eq(0),1.0)
                u=((t-mu)/sd).to_numpy()
                v=(r[names].to_numpy(dtype=float)-mu.to_numpy())/sd.to_numpy()
                beta=np.linalg.solve(u.T@u+np.eye(len(names)),u.T@(tr.y-tr.y.mean()).values)
                out[name+("x" if plus else "")]=out["U"]+v@beta
        rows.append(out)
    f=pd.DataFrame(rows)
    assert (f["last"]<f.origin).all()
    return f

def compare(f):
    rows=[]
    for mode,h in f.groupby("mode"):
        for p,metric in [(2,"MSE"),(1,"MAE")]:
            losses=h[["S","C","Sx","Cx","U","hold"]].sub(h.y,axis=0).abs().pow(p)
            year=h.target.dt.year
            for b in ["S","C"]:
                e=b+"x"
                def gain(g):return 1-g[e].sum()/g[b].sum()
                top=(losses[b]-losses[e]).nlargest(2).index
                rows.append(dict(mode=mode,base=b,metric=metric,n=len(h),first=h.origin.min(),final=h.origin.max(),
                    U=losses.U.mean(),hold=losses.hold.mean(),baseline=losses[b].mean(),expanded=losses[e].mean(),
                    gain=gain(losses),ex2020=gain(losses[year!=2020]),worst=gmin(losses,year,gain),
                    remove_two=gain(losses.drop(top)),best_two=" ".join(map(str,h.target.loc[top]))))
    return pd.DataFrame(rows)
def gmin(losses,year,gain):
    return min(gain(losses[year!=y]) for y in year.unique())

if __name__=="__main__":
    for i in range(411,414):Path(f"r{i}").mkdir(exist_ok=True)
    check()
    a=growth(rates())
    f=pd.concat([score(a,k) for k in ["full","clean"]],ignore_index=True)
    write(f,"r413/predictions.csv")
    s=compare(f)
    write(s,"r413/comparison.csv")
    c=s[(s["mode"]=="full")&(s["metric"]=="MSE")&(s["base"]=="C")].iloc[0]
    assert c.gain<0
    write(pd.DataFrame([dict(id="sloos-growth",asset="US_REAL_GDP",n=c.n,skill=c.gain,pass_screen=False,outcome="REJECTED")]),"r413/scores.csv")
    print(s.to_string(index=False))

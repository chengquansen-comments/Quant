"""US-RATES-TRANSFER 1.0. Estimated curve returns are only post-period labels."""
import xlrd,gzip,base64
from expect429 import survey,compare
from carry458 import source,history
from md432 import root,build,Path,pd,np,json,hashlib,out
from update import put
from turn422 import rolling
from match463 import vintage
source_path=Path("H:/Quant/data/local/data_center/raw/honghao2027_acm/a13b10ba5b28c69d6b6d3e34fd030121eaba4ec533e2b9f97823a14eae4e07c9.json.gz")
digest="509b1a2ba079ed4ca5bf2ec942111269c766b60e2c61f372fdb06227386456a2"
def curve():
    b=json.loads(gzip.decompress(source_path.read_bytes()))
    buf=base64.b64decode(b["payload"]["bytes_base64"])
    assert hashlib.sha256(buf).hexdigest()==digest==b["payload"]["sha256"]
    w=xlrd.open_workbook(file_contents=buf)
    def read(name):
        s=w.sheet_by_name("ACM "+name)
        a=pd.DataFrame([s.row_values(i) for i in range(1,s.nrows)],columns=s.row_values(0))
        a.index=pd.to_datetime(a.pop("DATE"),format="%d-%b-%Y")
        assert a.index.is_unique and a.index.is_monotonic_increasing
        assert np.isfinite(a.values).all()
        return a
    d=read("Daily")
    m=read("Monthly")
    overlap=d.reindex(m.index)
    all_present=overlap.notna().all(axis=1)
    gap=float((overlap-m).abs().max().max())
    diffs=m.values[:,:10]-m.values[:,10:20]-m.values[:,20:]
    print("monthly",len(m),all_present.sum(),gap,abs(diffs).max(),flush=True)
    assert gap<1e-7 and all_present.all() and abs(diffs).max()<1e-7
    m.index=m.index.to_period("M")
    assert m.index.equals(pd.period_range("1961-06","2026-10",freq="M"))
    p=Path("r492/inputs.json");p.parent.mkdir(exist_ok=True)
    report=dict(source=b["request"]["source_url"],sha256=digest,days=len(d),months=len(m),
        same_date=all_present.sum().item(),max_gap=gap,max_component_gap=float(abs(diffs).max()),
        survey_sha=hashlib.sha256((root/"medianLevel.xlsx").read_bytes()).hexdigest())
    if p.exists():assert json.loads(p.read_bytes())==report
    else:put(p,report)
    return m
def forecasts():
    f=survey()
    book=pd.ExcelFile(root/"medianLevel.xlsx")
    for k in ("TBILL","BOND"):
        x=pd.read_excel(book,sheet_name=k)
        x.index=pd.PeriodIndex.from_fields(year=x.YEAR,quarter=x.QUARTER,freq="Q")
        assert x.index.equals(pd.period_range("1968Q4","2026Q4",freq="Q"))
        f[k]=x[k+"2"]
        if k=="TBILL":f["forward"]=x[k+"6"]-x[k+"2"]
    f["quality_spread"]=f.BOND-f.TBILL
    a,_=source()
    carry=history(a)
    carry.index=pd.PeriodIndex(carry.index,freq="Q")
    f["probability"]=carry.probability
    f["signed"]=-carry.probability*carry.direction
    f["mature"]=f.index+5
    return f.join(build()[["slope","level_m","level_c","m","c"]])
def returns(df,idx):
    results={}
    for n in [2,5,10]:
        for comp in ["Y","TP","RNY","annual"]:
            t=idx.asfreq("M")+1
            prefix="ACM"+("Y" if comp=="annual" else comp)
            def get(h,m):
                s=df[prefix+f"{h:02}"].reindex(m).to_numpy()
                return 100*np.log1p(s/100) if comp=="annual" else s
            r=n*get(n,t)-(n-1)*get(n-1,t+12)-get(1,t)
            results[n,comp]=r
        assert np.nanmax(abs(results[n,"Y"]-results[n,"TP"]-results[n,"RNY"]))<1e-6
    return results
def score(a,i,k):
    if i in [493,494]:
        s=["TBILL","forward"]
        c=s+["quality_spread","g","p"]
        if i==493:extra=["gnext","pnext","Mean","gwidth","pwidth"]
        else:
            s+=["gnext","pnext"]
            c+=["gnext","pnext"]
            extra=["probability","signed"]
    else:
        s=["slope","level_m"]
        c=s+["level_c","g","p","gnext","pnext"]
        extra=["m","c"]
    z=rolling(a[a.mature<=pd.Period("2026Q3")],s,c,extra,24 if i==495 else 32,False)
    assert (z["last"]<z.origin).all() and (z.mature==z.origin+5).all()
    stats,ok=compare(z)
    supported=len(z)>=80 and z.origin.dt.year.nunique()>=20
    phases=[]
    for power in [1,2]:
        loss=z[["S","C","U","Sx","Cx"]].sub(z.y,axis=0).abs().pow(power)
        zero=z.y.abs().pow(power).mean()
        stats["zero"+str(power)]=zero
        ok=ok and max(loss.Sx.mean(),loss.Cx.mean())<zero
        for phase in range(4):
            g=loss[z.origin.array.asi8%4==phase]
            gs=1-g.Sx.sum()/g.S.sum()
            gc=1-g.Cx.sum()/g.C.sum()
            phases.append(dict(block=i,id=k,power=power,phase=phase,n=len(g),S_gain=gs,C_gain=gc))
            ok=ok and min(gs,gc)>0
    return dict(id=k,asset="US_"+k,n=len(z),skill=stats["C_gain"],pass_screen=bool(supported and ok),
                outcome="BLOCKED" if not supported else "EXPLORATORY" if ok else "REJECTED",**stats),phases,z.assign(id=k)
def run():
    from dispersion449 import panel
    df=curve()
    f=forecasts().join(panel()[["Mean","gwidth","pwidth"]])
    outcomes=returns(df,f.index)
    phases=[]
    for i in [493,494,495]:
        scores=[];fore=[]
        for (n,kind),y in outcomes.items():
            r,h,z=score(f.assign(y=y),i,str(n)+"-"+kind)
            scores.append(r);phases+=h;fore.append(z)
        table=pd.DataFrame(scores)
        out(table,f"r{i}/scores.csv")
        out(pd.concat(fore,ignore_index=True),f".local/rates{i}.csv")
        print(i,table[["id","n","S_gain","C_gain","outcome"]].round(4).to_string(index=False),flush=True)
    out(pd.DataFrame(phases),"r496/phase.csv")
    # GS10 in the first available quarter-end file after the selected month.
    vals={}
    reg=pd.read_csv("r463/index.csv").query("key=='GS10'")
    for r in reg.itertuples():
        q=pd.Period(r.q)
        v,stamp=vintage(q,"GS10")
        assert stamp["sha256"]==r.sha256
        vals[q-1]=v.get((q-1).asfreq("M")+1,np.nan)
    x=pd.Series(vals).sort_index().reindex(f.index)
    change=x.shift(-4)-x
    stats,h,z=score(f.assign(y=change),495,"GS10")
    out(pd.DataFrame([stats]),"r497/scores.csv")
    out(pd.DataFrame(h),"r497/phase.csv")
    comparison=[]
    for n in [2,5,10]:
        t=pd.DataFrame(dict(y=outcomes[n,"Y"],annual=outcomes[n,"annual"],TP=outcomes[n,"TP"],RNY=outcomes[n,"RNY"],
                              gs10=change),index=f.index)
        t=t[(t.index+5)<=pd.Period("2026Q3")].dropna()
        comparison.append(dict(years=n,n=len(t),first=t.index.min(),last=t.index.max(),corr=t.y.corr(t.gs10),
            corr_tp=t.TP.corr(t.gs10),corr_rn=t.RNY.corr(t.gs10),compounding_flip=(t.y*t.annual<0).sum()))
    out(pd.DataFrame(comparison),"r497/comparison.csv")
if __name__=="__main__":run()

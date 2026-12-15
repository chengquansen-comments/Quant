"""Real-time broad money quantities, price and production targets. US-MONEY v1."""
from rates497 import root,pd,np,Path,out,put,hashlib,json
from long436 import assets,features
from expect429 import survey,load,compare
from turn422 import rolling,metrics,valid,leads,frames
from md432 import build
from update import read
def quarterly():
    f=survey()
    g,p=load()
    for key,t in zip("gp",[g,p]):
        vals=[]
        for q in f.index:
            a=t.loc[q-5:q-1,q]
            current=100*np.log(a.iloc[-1]/a.iloc[0]) if a.notna().all() else np.nan
            future=t.loc[q:q+4,q+5] if q+5<=f.index[-1] else pd.Series(dtype=float)
            realised=100*np.log(future.iloc[-1]/future.iloc[0]) if len(future)==5 and future.notna().all() else np.nan
            vals.append((current,realised))
        f[key+"year"],f[key+"updated"]=zip(*vals)
        sp=pd.read_excel(root/"medianGrowth.xlsx",sheet_name="RGDP" if key=="g" else "PGDP")
        sp.index=pd.PeriodIndex.from_fields(year=sp.YEAR,quarter=sp.QUARTER,freq="Q")
        assert sp.iloc[:,3:7].shape[1]==4
        f[key+"forecast"]=100*np.log1p(sp.iloc[:,3:7]/100).mean(axis=1,skipna=False)
        f[key+"target"]=100*np.log1p(f[key+"first"]/100).rolling(4).mean().shift(-4)
    for k in ["year","forecast","target","updated"]:f["n"+k]=f["g"+k]+f["p"+k]
    return f
def quantity():
    v=pd.period_range("1965Q4","2026Q4",freq="Q")
    hashes={}
    audit=[];records=[]
    for k in ["m1","m2"]:
        file=root/(k+"QvMd.xlsx")
        hashes[file.name]=hashlib.sha256(file.read_bytes()).hexdigest()
        x=pd.read_excel(file,index_col=0)
        assert list(x)==[k.upper()+str(q)[2:] for q in v]
        x.index=pd.PeriodIndex(x.index.str.replace(":","-"),freq="M")
        x.columns=v
        assert x.index.is_monotonic_increasing and x.index.is_unique
        def values(q,edition):
            end=(q-1).asfreq("M")
            a=x.loc[end-12:end,edition]
            if len(a)!=13 or a.isna().any():return np.nan,np.nan,np.nan
            assert a.min()>0
            u,b,c=a.iloc[[0,6,12]]
            return 100*np.log(c/u),200*np.log(c/b),200*(np.log(c/b)-np.log(b/u))
        for q in v:
            t=x[q]
            if t.dropna().empty:continue
            y,h,d=values(q,q)
            a,b,c=values(q,v[-1])
            audit.append(dict(axis=k,edition=q,observation=(q-1).asfreq("M"),first=t.first_valid_index(),
               last=t.last_valid_index(),annual=y,speed=h,accel=d,updated_annual=a,updated_speed=b,updated_accel=c))
            if k=="m2" and q<v[-1]:records.append(dict(q=q,money=y,pulse=d))
    a=pd.DataFrame(audit)
    p=Path("r550/inputs.json")
    if p.exists():assert read(p)==hashes
    out(a,"r550/versions.csv")
    put(p,hashes)
    return pd.DataFrame(records).set_index("q")
def checks(f):
    out(leads(f.loc["1971Q2":],["g","p","pulse"]),"r551/lag.csv")
    x=build()[["m","c","slope"]].join(f[["money","pulse"]])
    rows=[]
    for k in ["money","pulse"]:
        for other in ["m","c","slope"]:
            b=x[[k,other]].dropna()
            both=b[k]*b[other]
            rows.append(dict(source=k,other=other,n=len(b),same=(both>0).sum(),opposite=(both<0).sum(),
                 zero=(both==0).sum(),rank=b[k].rank().corr(b[other].rank())))
    out(pd.DataFrame(rows),"r551/overlap.csv")
    diffs=[]
    for k in "gpn":
        a=f.loc["1971Q2":,[k+"target",k+"updated",k+"forecast"]].dropna()
        u,v,fc=[a[c] for c in a]
        diffs.append(dict(axis=k,n=len(a),first=a.index.min(),last=a.index.max(),median_gap=(u-v).abs().median(),
                          opposite=(u*v<0).sum(),surprise_sign_change=((u-fc)*(v-fc)<0).sum()))
    out(pd.DataFrame(diffs),"r554/changes.csv")
def fit(i,k,a,s,c,benchmark=None):
    binary=i==555
    z=rolling(a[a.mature<=pd.Period("2026Q3")],s,c,["money","pulse"],40,binary)
    if binary:r=metrics(z);ok=valid(r)
    else:r,ok=compare(z)
    eligible=len(z)>=100 and r["years"]>=20
    if binary:
        r["positive"]=int(z.y.sum())
        eligible=eligible and min(r["positive"],len(z)-r["positive"])>=30
    details=[]
    if benchmark:
        z["ref"]=a[benchmark].loc[z.origin].values
    for power in ([2] if binary else [2,1]):
        cols=["S","C","Sx","Cx"]+(["ref"] if benchmark else [])
        e=z[cols].sub(z.y,axis=0).abs().pow(power)
        if benchmark:
            r["ref"+str(power)]=e.ref.mean()
            ok=ok and max(e.Sx.mean(),e.Cx.mean())<e.ref.mean()
        era=z.origin.dt.year<2000
        groups=[("pre2000",era),("2000_on",~era)]
        if i in [552,553]:
            groups+=[("phase"+str(j),z.origin.array.asi8%4==j) for j in range(4)]
        for name,idx in groups:
            if not idx.any():continue
            part=e[idx].mean()
            gs=1-part.Sx/part.S
            gc=1-part.Cx/part.C
            details.append(dict(id=k,sample=name,power=power,n=idx.sum(),vs_S=gs,vs_C=gc))
            if name.startswith("phase") or min(era.sum(),(~era).sum())>=20:ok=ok and min(gs,gc)>0
    row=dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=bool(ok and eligible),
             outcome="BLOCKED" if not eligible else "EXPLORATORY" if ok else "REJECTED",**r)
    return row,details,z.assign(asset=k)
def stage(f):
    path=pd.read_csv(".local/r457.csv")
    for k in "gp":
        a=path[(path.axis==k)&(path.h==2)].copy()
        a.index=pd.PeriodIndex(a.origin,freq="Q")
        col="S" if k=="g" else "C"
        assert (pd.PeriodIndex(a["last"],freq="Q")<a.index).all()
        f[k+"carry"]=a[col]
        f[k+"flip"]=a.y
        f[k+"side"]=a.sign
def main():
    f=quarterly().join(quantity())
    checks(f)
    stage(f)
    eq=assets()
    for i in [552,553,555,556,557]:
        rows=[];check=[];forecast=[]
        for k in (["g","p","n"] if i in [552,553] else ["g","p"] if i==555 else list(eq)):
            if i in [552,553]:
                t=f.assign(mature=f.index+5,y=f[k+"target"])
                if i==553:t["y"]=t.y-t[k+"forecast"]
                t["direct"]=t[k+"forecast"] if i==552 else 0.
                s=[k+"year"]
                c=s+["g","p","pyear" if k=="g" else "gyear",k+"forecast"]
                ref="direct"
            elif i==555:
                t=f.assign(mature=f.index+3,y=f[k+"flip"])
                s=[k+"carry"]
                c=s+[k+"side","g","p",k+"next"]
                ref=k+"carry"
            else:
                t=features(k,eq,f)
                if i==557:
                    risk=np.log(np.sqrt(eq[k].pow(2).rolling(3).mean()))
                    risk=risk[risk.index.month%3==0].copy()
                    risk.index=risk.index.asfreq("Q")
                    t["y"]=risk.shift(-1)
                    t["recent"]=risk.shift(1)
                s=["recent","gyear","pyear"]
                c=s+["annual","risk"]+(["market"] if k!="market" else []) if i==556 else s+["annual","risk","gnext","pnext","g","p"]
                ref=None
            row,d,z=fit(i,k,t,s,c,ref)
            rows.append(row);check+=d;forecast.append(z)
        a=pd.DataFrame(rows)
        out(a,f"r{i}/scores.csv")
        out(pd.DataFrame(check),f"r{i}/subsets.csv")
        out(pd.concat(forecast,ignore_index=True),f".local/money{i}.csv")
        print(i,a[["id","n","S_gain","C_gain","C_year","C_trim","outcome"]].round(4).to_string(index=False),flush=True)
if __name__=="__main__":main()

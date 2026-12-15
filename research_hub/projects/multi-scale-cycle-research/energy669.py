"""Real time US-CPI vs lagged oil prices. Diagnostics stay outside features."""
from month437 import data
from get485 import root
from turn422 import rolling,out,metrics,valid,corr,Path,np,pd,json,hashlib
from long436 import assets
from get498 import p,zipfile,io
def inputs():
    f=data().loc[:"2026-11"].copy()
    records=[]
    for label,k in [("core","pcpix"),("headline","pcpi")]:
        raw=root/(k+"MvMd.xlsx")
        assert hashlib.sha256(raw.read_bytes()).hexdigest()==json.loads(Path("r485/inputs.json").read_bytes())[k]["sha256"]
        x=pd.read_excel(raw,index_col=0)
        dates=pd.period_range("1998-11","2026-11",freq="M")
        assert list(x)==[k.upper()+str(t.year)[-2:]+"M"+str(t.month) for t in dates]
        x.columns=dates
        x.index=pd.PeriodIndex(x.index.str.replace(":","-"),freq="M")
        q=[]
        for t in dates:
            a=x.loc[t-7:t-1,t]
            assert len(a)==7 and a.dropna().gt(0).all()
            def three(s):
                return 100*np.log(s.iloc[-1]/s.iloc[0]) if s.notna().all() else np.nan
            q.append(dict(t=t,latest=three(a.iloc[-4:]),past=three(a.iloc[:4])))
        d=pd.DataFrame(q).set_index("t")
        f[label]=d.latest
        f[label+"_past"]=d.past
        f[label+"_aligned"]=d.latest.shift()
        f[label+"_t3"]=d.latest.shift(-4)
        f[label+"_t6"]=d.latest.shift(-7)
        records.append(dict(series=k,n=len(f),complete=f[label].count(),last=f[label].last_valid_index(),
            missing=" ".join(map(str,f.index[f[label].isna()]))))
    f["gap"]=f.headline-f.core
    f["relative"]=f.oil-f.core_aligned
    y=f.relative.dropna()
    records.append(dict(series="oil_minus_core",n=len(f),complete=y.count(),last=y.index.max(),
        missing=" ".join(map(str,f.index[f.relative.isna()])),positive=y.gt(0).sum(),negative=y.lt(0).sum(),
        top3_squared=y.pow(2).nlargest(3).sum()/y.pow(2).sum()))
    out(pd.DataFrame(records),"r662/coverage.csv")
    return f
def predict(a,y,s,c,h,k,i):
    d=a.assign(y=y,mature=a.index+h)
    z=rolling(d[d.mature<=pd.Period("2026-11")],s,c,["relative"],84,False)
    z["hold"]=a.loc[z.origin,s[0]].values
    assert (z.mature<=pd.Period("2026-11")).all() and (z["last"]<z.origin).all()
    r={};check=[];passed=True
    for power in [2,1]:
        g=metrics(z,power)
        e=z[["S","C","Sx","Cx","hold"]].sub(z.y,axis=0).abs().pow(power)
        g["hold"]=e.hold.mean()
        passed=passed and valid(g) and max(g["Sx"],g["Cx"])<g["hold"]
        for b in ["S","C"]:
            gain=e[b]-e[b+"x"]
            scores=gain.rolling(12).sum().values
            _,v,w=max((scores[v]+scores[w],v,w) for v in range(11,len(z)-12) for w in range(v+12,len(z)))
            mask=np.ones(len(z),bool);mask[v-11:v+1]=False;mask[w-11:w+1]=False
            g["blocks_"+b]=gain[mask].sum()/e.loc[mask,b].sum()
            share=gain.groupby(z.origin.dt.year).sum().gt(0).mean()
            g["yearshare_"+b]=share
            passed=passed and share>.5 and g["blocks_"+b]>0
        eras=[("early",z.origin.dt.year<2020),("shock",z.origin.dt.year.between(2020,2021)),("recent",z.origin.dt.year>2021)]
        for name,ix in eras+[("phase"+str(j),z.origin.array.asi8%3==j) for j in range(3)]:
            u=e[ix].sum()
            sg,cg=1-u.Sx/u.S,1-u.Cx/u.C
            check.append(dict(block=i,series=k,power=power,n=ix.sum(),sample=name,S=sg,C=cg))
            if name.startswith("phase"):passed=passed and min(sg,cg)>0
        if power==2:r.update(g)
        else:r.update({"mae_"+name:v for name,v in g.items() if name not in ("first","final","years")})
    eligible=len(z)>=120 and r["years"]>=10
    row=dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=bool(eligible and passed),
               outcome="BLOCKED" if not eligible else "EXPLORATORY" if passed else "REJECTED",**r)
    return row,check,z.assign(series=k)
def post(f):
    a=[]
    for k in ["core","headline"]:
        for h in ["aligned","t3","t6"]:
            cols=["oil",k+"_"+h,"ip","m","c"]
            b=f[cols].dropna()
            for when,d in [("all",b),("early",b.loc[:"2019"]),("shock",b.loc["2020":"2021"]),("recent",b.loc["2022":])]:
                a.append(dict(axis=k,h=h,sample=when,n=len(d),rho=corr(d,0),partial=corr(d,1)))
    out(pd.DataFrame(a),"r666/lead.csv")
def main():
    f=inputs()
    post(f)
    checks=[];pts=[]
    eq=assets()
    with zipfile.ZipFile(p) as z:lines=z.read(z.namelist()[0]).decode("latin1").splitlines()
    raw=pd.read_csv(io.StringIO("\n".join(lines[4:-2])),index_col=0)
    raw.index=pd.to_datetime(raw.index.astype(str),format="%Y%m%d")
    daily=np.log1p((raw["Mkt-RF"]+raw.RF)/100)
    agg=daily.pow(2).groupby(daily.index.to_period("M")).agg(["sum","count"]).rolling(12).sum()
    f["yr"]=eq.market.rolling(12).sum().shift()
    f["vr"]=(.5*np.log(agg["sum"]/agg["count"])).shift()
    for i,keys in [(663,["core"]),(664,["headline"]),(665,["core","headline"]),
                    (667,["market","Chips","Banks","Oil","Gold","Util"]),(668,["market","Chips","Banks","Oil","Gold","Util"])]:
        scores=[];forecasts=[]
        for k in keys:
            if i<=665:
                y=f[k+"_t6" if i==665 else k+"_t3"]
                s=[k];c=s+[k+"_past","gap","ip","m","c"]
                h=7 if i==665 else 4
            else:
                series=eq[k].rolling(3).sum() if i==667 else np.log(np.sqrt(eq[k].pow(2).rolling(3).mean()))
                f["recent"]=series.shift()
                y=series.shift(-3)
                s=["recent"];c=s+["yr","vr","m","c"]
                h=5
            row,subs,z=predict(f,y,s,c,h,k,i)
            scores.append(row);checks+=subs;forecasts.append(z)
            e=(z.C-z.y)**2-(z.Cx-z.y)**2
            pts.append(dict(block=i,asset=k,net=e.sum(),top2=e.nlargest(2).sum(),best=" ".join(map(str,z.origin[e.nlargest(2).index])),
                           during_2020=e[z.origin.dt.year.between(2020,2021)].sum()))
        result=pd.DataFrame(scores)
        out(result,f"r{i}/scores.csv")
        out(pd.concat(forecasts,ignore_index=True),f".local/energy{i}.csv")
        print(i,result[["id","n","S_gain","C_gain","C_year","blocks_C","outcome"]].round(4).to_string(index=False))
    out(pd.DataFrame(checks),"r666/subsets.csv")
    out(pd.DataFrame(pts),"r669/terms.csv")
if __name__=="__main__":main()

"""US-MD v1.0. Long-horizon US factor outcomes and monetary/credit extensions."""
from turn422 import rolling,metrics,valid,direction,reversal,out,pd,np,Path
from md432 import root,build,ZipFile,re,io
from expect429 import survey,compare
def monthly(n):
    z=ZipFile(root/n)
    lines=z.read(z.namelist()[0]).decode("latin1").splitlines()
    pos=next(i for i,line in enumerate(lines) if re.match(r"^\d{6},",line))
    hi=pos
    while hi<len(lines) and re.match(r"^\d{6},",lines[hi]):hi+=1
    if n=="ff49.zip":assert "Average Value Weighted Returns -- Monthly" in lines[pos-2]
    x=pd.read_csv(io.StringIO("\n".join(lines[pos-1:hi])),index_col=0)
    x.index=pd.to_datetime(x.index.astype(str),format="%Y%m").to_period("M")
    assert x.index.equals(pd.period_range(x.index.min(),"2026-10",freq="M"))
    x.columns=x.columns.str.strip()
    return x.mask(x<=-99.99)/100
def assets():
    ff=monthly("ff5.zip")
    a=ff[["SMB","HML","RMW","CMA"]].copy()
    a["market"]=ff["Mkt-RF"]+ff.RF
    r=np.log1p(a)
    w=monthly("ff49.zip")
    for key in ["Chips","Banks","Oil","Gold","Util"]:
        r[key]=np.log1p(w[key])-r.market
    assert r.notna().all().all()
    return r
def features(k,r,base):
    x=base.copy()
    for col,v in [("recent",r[k].rolling(3).sum()),("annual",r[k].rolling(12).sum()),
                  ("risk",np.sqrt(r[k].pow(2).rolling(12).mean())),("market",r.market.rolling(3).sum())]:
        a=v[v.index.month%3==0].copy()
        a.index=a.index.asfreq("Q")
        x[col]=a.shift(1)
        if col=="recent":x["y"]=a.shift(-1)
    x["mature"]=x.index+2
    return x[x.mature<=pd.Period("2026Q3")]
def stats(z,asset,strict=True):
    if strict:r,ok=compare(z)
    else:
        r=metrics(z)
        ok=valid(r)
        r["positive"]=int(z.y.sum())
    eligible=len(z)>=60 and r["years"]>=8 and (strict or min(z.y.sum(),len(z)-z.y.sum())>=15)
    ok=bool(ok and eligible)
    return dict(asset=asset,n=len(z),skill=r["C_gain"],pass_screen=ok,outcome="EXPLORATORY" if ok else "REJECTED" if eligible else "BLOCKED",**r)
def report(i,results,panels):
    s=pd.DataFrame(results)
    out(s,f"r{i}/scores.csv")
    out(pd.concat(panels,ignore_index=True),f".local/long{i}.csv")
    print(i,s[[k for k in ["id","n","positive","S_gain","C_gain","C_trim","C_year","C_ex","outcome"] if k in s]].round(4).to_string(index=False),flush=True)
    checks=[]
    for p in panels:
        for name,a in [("all",p),("early",p[p.origin<pd.Period("2015Q1")]),("published",p[p.origin>=pd.Period("2015Q1")])]:
            if len(a)<3:continue
            for b in ["S","C"]:
                delta=(a[b]-a.y)**2-(a[b+"x"]-a.y)**2
                sums=delta.groupby(a.origin.dt.year).sum()
                checks.append(dict(sample=name,id=p.id.iloc[0],base=b,n=len(a),years=len(sums),
                          n_positive_years=int(sums.gt(0).sum()),skill=1-(a[b+"x"]-a.y).pow(2).sum()/(a[b]-a.y).pow(2).sum(),
                          top=" ".join(map(str,a.origin.loc[delta.nlargest(2).index]))))
    out(pd.DataFrame(checks),f"r{i}/subsets.csv")
def returns(f):
    r=assets()
    for i in [433,434]:
        tests=[];panels=[]
        for k in r:
            a=features(k,r,f)
            s=["recent"]
            c=s+["annual","risk"]+(["market"] if k!="market" else [])
            if i==433:
                extra=["g","p","gnow","gnext","pnow","pnext"]
            else:
                s+=["g","p","slope"]
                c+=["g","p","slope"]
                extra=["m","c"]
            z=rolling(a,s,c,extra,40 if i==433 else 24,False)
            tests.append(dict(id=k,**stats(z,k)))
            panels.append(z.assign(id=k))
        report(i,tests,panels)
def macro(f):
    for i in [435,436]:
        tests=[];panels=[]
        for k in ["g","p"]:
            for h in ([1,2] if i==435 else [1]):
                a=f.copy()
                s=[k,"sign","slope"]
                c=s+["lag","g_recent","p_recent",k+"now",k+"next"]
                a["lag"]=a[k].shift()
                a["sign"]=direction(a[k])
                a["mature"]=a.index+h+1
                a["y"]=reversal(a[k],h) if i==435 else a[k+"first"].shift(-1)
                a=a[a.mature<=pd.Period("2026Q3")]
                z=rolling(a,s,c,["m","c"],24,i==435)
                r=stats(z,"US_"+k,i==436)
                if i==436:
                    spf=a.loc[z.origin,k+"next"].values
                    z["spf"]=spf
                    r["direct"]=float(((z.y-spf)**2).mean())
                    r["abs_direct"]=float(abs(z.y-spf).mean())
                    if r["direct"]<=max(r["Sx"],r["Cx"]) or r["abs_direct"]<=max(r["abs_Sx"],r["abs_Cx"]):
                        r.update(pass_screen=False,outcome="REJECTED" if r["outcome"]!="BLOCKED" else "BLOCKED")
                code=k+"-"+str(h)
                tests.append(dict(id=code,**r))
                panels.append(z.assign(id=code))
        report(i,tests,panels)
if __name__=="__main__":
    m=build()
    a=survey().join(m[["m","c","slope"]])
    returns(a)
    macro(a)

"""US-EXPECTATIONS 1.2. Future release surprises never enter forecasting inputs."""
from expect429 import survey,compare,root,hashlib,json
from long436 import features,assets
from turn422 import rolling,metrics,valid,pd,np,out,Path
from update import put
def panel():
    f=survey()
    hashes={}
    info=[]
    for k,label in [("g","RGDP"),("p","PGDP")]:
        p=root/f"Dispersion_{label}.xlsx"
        hashes[p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
        a=pd.read_excel(p,sheet_name="D2",skiprows=9)
        assert a.columns[6]==label+"_D2(T+1)"
        a.index=pd.PeriodIndex(a.iloc[:,0],freq="Q")
        assert a.index.equals(pd.period_range("1968Q4","2026Q4",freq="Q"))
        diff=(a.iloc[:,5]-a.iloc[:,4]-a.iloc[:,6]).abs()
        assert diff.max()<.000201 and a.iloc[:,6].ge(0).all()
        f[k+"width"]=a.iloc[:,6]
        info.append(dict(series=k+"width",n=len(a),zero=(a.iloc[:,6]==0).sum(),max_gap=diff.max()))
    for label in ["Mean","Median"]:
        p=root/(label+"_RECESS_Level.xlsx")
        hashes[p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
        a=pd.read_excel(p)
        a.index=pd.PeriodIndex.from_fields(year=a.YEAR,quarter=a.QUARTER,freq="Q")
        assert a.index.equals(pd.period_range("1968Q4","2026Q4",freq="Q"))
        assert a.RECESS2.dropna().between(0,100).all()
        f[label]=a.RECESS2/100
        info.append(dict(series=label,n=a.RECESS2.count(),zero=a.RECESS2.eq(0).sum()))
    out(pd.DataFrame(info),"r444/support.csv")
    file=Path("r444/inputs.json")
    if file.exists():assert json.loads(file.read_bytes())==hashes
    else:put(file,hashes)
    f["mature"]=f.index+2
    return f
def test(f,cols,base,extra,binary=False):
    return rolling(f[f.mature<=pd.Period("2026Q3")],cols,base,extra,40,binary)
def results(z,k,binary=False,required=True):
    if binary:r=metrics(z);ok=valid(r)
    else:r,ok=compare(z)
    eligible=required and len(z)>=100 and r["years"]>=20
    passed=bool(ok and eligible)
    return dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=passed,
           outcome="EXPLORATORY" if passed else "REJECTED" if eligible else "BLOCKED",**r)
def contraction(f):
    a=f.copy()
    y=a.gfirst.shift(-1)
    a["y"]=y.lt(0).astype(float).where(y.notna())
    a=a.dropna(subset=["Mean","Median"])
    z=test(a,["gnext"],["gnext","gnow","g_recent","g"],[],True)
    z["Sx"]=a.Mean.loc[z.origin].values
    z["Cx"]=z.Sx
    z["median"]=a.Median.loc[z.origin].values
    positive=z[z.y==1].origin
    periods=pd.PeriodIndex(positive)
    episodes=len(periods.difference(periods+1))
    summary=results(z,"US_contraction",True,len(periods)>=30 and episodes>=15)
    summary.update(negative_quarters=len(periods),runs=episodes,median_brier=((z["median"]-z.y)**2).mean())
    out(pd.DataFrame([summary]),"r445/scores.csv")
    out(z,"r445/predictions.csv")
    bins=[]
    for j in range(10):
        g=z[(z.Sx>=j/10)&(z.Sx<(j+1)/10+int(j==9))]
        bins.append(dict(lower=j/10,upper=(j+1)/10,n=len(g),years=g.origin.dt.year.nunique(),estimate=g.Sx.mean(),
                    frequency=g.y.mean(),events=g.y.sum()))
    out(pd.DataFrame(bins),"r445/calibration.csv")
    print("contraction",len(z),len(periods),episodes,summary["skill"])
def surprise(f):
    rows=[];forecast=[]
    for k in "gp":
        a=f.copy()
        y=np.log1p(abs(a[k+"first"].shift(-1)-a[k+"next"]))
        a["y"]=y
        a["past"]=y.shift(2)
        a["past4"]=a.past.rolling(4).mean()
        z=test(a,["past"],["past","past4",k+"now",k+"next",k],[k+"width"])
        rows.append(results(z,k))
        forecast.append(z.assign(axis=k))
    out(pd.DataFrame(rows),"r446/scores.csv")
    out(pd.concat(forecast,ignore_index=True),"r446/predictions.csv")
def exposures(r,f):
    rows=[]
    for k in r:
        a=features(k,r,f)
        a["G"]=f.gfirst.shift(-1)-a.gnext
        a["P"]=f.pfirst.shift(-1)-a.pnext
        cols=["gnext","pnext","G","P"]
        b=a.dropna(subset=["y"]+cols)
        # Recheck alignment against the full release calendar.
        for key in ["g","p"]:
            assert np.allclose(b[key.upper()].values+b[key+"next"].values,f.loc[b.index+1,key+"first"].values)
        y=(b.index+1).year
        groups=[("all",b),("through1999",b[y<=1999]),("2000_on",b[y>=2000]),
                    ("ex2020",b[(y<2020)|(y>2021)])]
        groups.extend(("drop_"+key,b.drop(b[key].abs().nlargest(2).index)) for key in ("G","P"))
        for name,d in groups:
            x=d[cols]
            sd=x.std(ddof=0)
            A=((x-x.mean())/sd).to_numpy()
            ret=d.y.to_numpy()*100
            B=np.linalg.lstsq(A,ret-ret.mean(),rcond=None)[0]
            z=A@B
            rows.append(dict(asset=k,sample=name,n=len(d),first=d.index.min(),final=d.index.max(),
                R2=1-np.sum((ret-ret.mean()-z)**2)/np.sum((ret-ret.mean())**2),**dict(zip(cols,B/sd.values))))
    out(pd.DataFrame(rows),"r447/exposures.csv")
def price_tests(r,f):
    for i in [448,449]:
        rows=[];byyr=[];pred=[]
        for k in r:
            a=features(k,r,f)
            risk=np.log(np.sqrt(r[k].pow(2).rolling(3).mean()))
            risk=risk[risk.index.month%3==0].copy()
            risk.index=risk.index.asfreq("Q")
            if i==449:
                a["y"]=risk.shift(-1)
                a["recent"]=risk.shift(1)
            cols=["recent","annual","risk","gnext","pnext","g","p"]
            z=test(a,["recent"],cols,["gwidth","pwidth","Mean"])
            rows.append(results(z,k))
            pred.append(z.assign(asset=k))
            for year,u in z.groupby(z.origin.dt.year):
                losses=u[["U","S","Sx","C","Cx"]].sub(u.y,axis=0).pow(2)
                byyr.append(dict(asset=k,year=year,n=len(u),**losses.mean().to_dict()))
        out(pd.DataFrame(rows),f"r{i}/scores.csv")
        out(pd.DataFrame(byyr),f"r{i}/years.csv")
        out(pd.concat(pred,ignore_index=True),f".local/dispersion{i}.csv")
if __name__=="__main__":
    f=panel()
    contraction(f)
    surprise(f)
    r=assets()
    exposures(r,f)
    price_tests(r,f)
    for j in [446,448,449]:
        t=pd.read_csv(f"r{j}/scores.csv")
        print(j,t[["id","n","S_gain","C_gain","C_trim","C_year","C_ex","outcome"]].round(4).to_string(index=False))

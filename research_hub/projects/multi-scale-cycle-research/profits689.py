"""US-PROFIT-CLOCK v1.0. Definition break fixed ex ante."""
from long436 import assets,features,monthly
from expect429 import survey,pd,np,json,root,hashlib,Path,out,rolling,compare
from update import put,read
dates=pd.period_range("1968Q4","2026Q3",freq="Q")
cut=pd.Period("2007Q1")
def source():
    files=["NCPROFATQvQd.xlsx","NCPROFATWQvQd.xlsx","medianLevel.xlsx","medianGrowth.xlsx"]
    hashes={k:hashlib.sha256((root/k).read_bytes()).hexdigest() for k in files}
    reg=Path("r683/inputs.json")
    reg.parent.mkdir(exist_ok=True)
    if reg.exists():assert hashes==read(reg)
    else:put(reg,hashes)
    ledger=[]
    for k,start in [("NCPROFAT","1965Q4"),("NCPROFATW","1981Q1")]:
        z=pd.read_excel(root/(k+"QvQd.xlsx"),index_col=0)
        z.index=pd.PeriodIndex(z.index.str.replace(":",""),freq="Q")
        seq=pd.period_range(start,"2026Q4",freq="Q")
        assert list(z)==[k+str(q)[2:] for q in seq]
        z.columns=seq
        for q in seq[:-1]:
            if q<dates[0] or z[q].notna().sum()==0:continue
            last=z[q].last_valid_index()
            x=z.loc[q-6:q-2,q]
            row=dict(code=k,edition=q,last=last,age=(q-last).n,known=False)
            if x.gt(0).all() and len(x)==5:
                row.update(known=True,annual=100*np.log(x.iloc[-1]/x.iloc[0]),
                    momentum=200*np.log(x.iloc[-1]*x.iloc[0]/x.iloc[2]**2),
                    growth=400*np.log(x.iloc[-1]/x.iloc[-2]))
            ledger.append(row)
    d=pd.DataFrame(ledger)
    out(d,"r683/records.csv")
    a,b=[d[d.code.eq(k)].set_index("edition") for k in ["NCPROFAT","NCPROFATW"]]
    comp=[]
    for k in ["growth","annual","momentum"]:
        x=a[k].to_frame("old").join(b[k].rename("new")).dropna()
        g=x.old-x.new
        comp.append(dict(field=k,n=len(x),flips=(x.old*x.new<0).sum(),median_abs=g.abs().median(),
                       largest=g.abs().max(),max_origin=g.abs().idxmax()))
    out(pd.DataFrame(comp),"r684/definitions.csv")
    f=survey().reindex(dates)
    lev,gr=[pd.read_excel(root/p,sheet_name="CPROF") for p in files[2:]]
    checks=[]
    for r in [lev,gr]:
        r.index=pd.PeriodIndex.from_fields(year=r.YEAR,quarter=r.QUARTER,freq="Q")
        assert r.index.equals(pd.period_range("1968Q4","2026Q4",freq="Q"))
    for j in [2,3,4]:
        v=100*((lev[f"CPROF{j}"]/lev[f"CPROF{j-1}"])**4-1)
        gap=abs(v-gr[f"dcprof{j}"])
        assert gap.max()<.001
        checks.append(dict(lead=j-2,n=gap.count(),max_abs=gap.max()))
    out(pd.DataFrame(checks),"r683/survey.csv")
    f["prof"]=100*np.log1p(gr.dcprof3/100)
    f["news"]=f.prof-100*np.log1p(gr.dcprof4.shift(1)/100)
    f.loc[cut,"news"]=np.nan
    f["margin"]=f.prof-100*np.log1p(f.gnext/100)-100*np.log1p(f.pnext/100)
    known=pd.concat([a.loc[a.index<cut],b.loc[b.index>=cut]]).sort_index()
    f=f.join(known[["annual","momentum","growth"]])
    f["earnings"]=f.growth.shift(-3)
    f.loc[(f.index<cut)&(f.index+3>=cut),"earnings"]=np.nan
    check=[]
    for name,g in [("old",f.loc[:cut-1]),("new",f.loc[cut:])]:
        s=g.dropna(subset=["earnings","prof","news"])
        diff=s.earnings-s.prof
        check.append(dict(method=name,n=len(s),opposite=(s.prof*s.earnings<0).sum(),first=s.index.min(),last=s.index.max(),
              median_absolute=diff.abs().median(),median_signed=diff.median(),rank=s.prof.rank().corr(s.earnings.rank())))
    out(pd.DataFrame(check),"r685/forecast.csv")
    return f
def prices():
    r=assets()
    return r.join(np.log1p(monthly("ff49.zip")[["Autos","Hshld","Food"]]).sub(r.market,axis=0),how="left")
def run():
    f=source()
    market=prices()
    detail=[]
    for i,keys in [(686,["profit"]),(687,["g","p"]),(688,["market","RMW","Chips","Banks","Autos","Hshld","Food"])]:
        scores=[];panels=[]
        for k in keys:
            if i==686:
                a=f.assign(mature=f.index+3,y=f.earnings)
                s=["growth"];c=s+["annual","momentum","gnext","pnext"]
                extra=["prof","news"];direct="prof"
            elif i==687:
                a=f.assign(mature=f.index+2,y=f[k+"first"].shift(-1))
                s=[k+"known",k]
                c=s+["gnext","pnext","p" if k=="g" else "g"]
                extra=["margin","news"];direct=k+"next"
            else:
                a=features(k,market,f)
                s=["recent"];c=s+["annual","risk","gnext","pnext"]
                extra=["margin","news"];direct=None
            for label,idx in [("old",(a.index<cut)&(a.mature<cut)),("new",(a.index>=cut)&(a.mature<=dates.max()))]:
                v=a[idx]
                g=rolling(v,s,c,extra,32,False)
                if g.empty:raise ValueError("no score")
                assert (g["last"]<g.origin).all()
                supported=len(g)>=60 and g.origin.dt.year.nunique()>=15
                r,passed=compare(g)
                if direct:g["direct"]=a[direct].loc[g.origin].values
                for power in [2,1]:
                    if direct:
                        r[f"direct{power}"]=(g.direct-g.y).abs().pow(power).mean()
                        passed=passed and r[f"direct{power}"]>max((g[name]-g.y).abs().pow(power).mean() for name in ["Sx","Cx"])
                    for b in ["S","C"]:
                        loss=(g[b]-g.y).abs().pow(power)
                        change=loss-(g[b+"x"]-g.y).abs().pow(power)
                        sums=change.rolling(4).sum().values
                        _,l,j=max((sums[l]+sums[j],l,j) for l in range(3,len(g)-4) for j in range(l+4,len(g)))
                        keep=np.ones(len(g),dtype=bool)
                        keep[l-3:l+1]=False;keep[j-3:j+1]=False
                        skill=change[keep].sum()/loss[keep].sum()
                        passed=passed and skill>0
                        detail.append(dict(block=i,method=label,asset=k,base=b,power=power,n=len(g),
                            first=g.origin.min(),last=g.origin.max(),net=change.sum(),top=change.nlargest(2).sum(),
                            top_dates=" ".join(map(str,g.origin.loc[change.nlargest(2).index])),without_two_blocks=skill))
                scores.append(dict(id=label+"-"+k,asset=k,n=len(g),skill=r["C_gain"],pass_screen=bool(supported and passed),
                      outcome="BLOCKED" if not supported else "EXPLORATORY" if passed else "REJECTED",**r))
                panels.append(g.assign(asset=k,method=label))
        z=pd.DataFrame(scores)
        out(z,f"r{i}/scores.csv")
        out(pd.concat(panels,ignore_index=True),f".local/profits{i}.csv")
        print(i,z[["id","n","S_gain","C_gain","C_year","outcome"]].round(4).to_string(index=False))
    out(pd.DataFrame(detail),"r689/concentration.csv")
if __name__=="__main__":run()

"""US-EXPECT v1.0. Align survey forecasts by target and evaluate real-time labels."""
from turn422 import frames,rolling,reversal,direction,out,metrics,valid,pd,np,hashlib,Path,json
from cycle416 import load
from getspf426 import root
def registry():
    files=[root/"medianGrowth.xlsx",root/"p_first_second_third.xlsx",root.parent/"routput_first_second_third.xlsx"]
    r={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    assert r[files[-1].name]==json.loads(Path("r411/inputs.json").read_bytes())[files[-1].name]["sha256"]
    file=Path("r426/inputs.json")
    file.parent.mkdir(exist_ok=True)
    if file.exists():assert json.loads(file.read_bytes())==r
    else:file.write_text(json.dumps(r,indent=2)+"\n",encoding="utf8")
    return files
def survey():
    book,p,g=registry()
    v=frames()[1].copy()
    for k,sheet,raw in [("p","PGDP",p),("g","RGDP",g)]:
        z=pd.read_excel(book,sheet_name=sheet)
        assert list(z)==["YEAR","QUARTER"]+["d"+sheet.lower()+str(i) for i in range(2,7)]
        z.index=pd.PeriodIndex.from_fields(year=z.YEAR,quarter=z.QUARTER,freq="Q")
        assert z.index.equals(pd.period_range("1968Q4","2026Q4",freq="Q"))
        for j,name in enumerate(["now","next","then"],2):
            v[k+name]=z.iloc[:,j]
        v[k+"revision"]=v[k+"next"]-v[k+"then"].shift()
        f=pd.read_excel(raw,sheet_name="DATA",skiprows=4)
        f.index=pd.PeriodIndex(f.Date.str.replace(":",""),freq="Q")
        assert f.index.equals(pd.period_range("1965Q3","2026Q3",freq="Q"))
        v[k+"known"]=f.First.shift(1)
        v[k+"first"]=f.First
    return v
def implied(s,v):
    assert (np.array(v)>-100).all()
    extended=list(s)
    for r in v:extended.append(extended[-1]*(1+r/100)**.25)
    def delta(i):
        a,b,c=extended[i-4],extended[i-2],extended[i]
        return 100*((c/b)**2-(b/a)**2)
    return np.array([delta(i) for i in range(4,8)])
def mechanical(f):
    rows=[]
    for k,levels in zip(["g","p"],load()):
        for q,r in f.loc["1968Q4":].iterrows():
            if pd.isna(r[k]):continue
            s=levels.loc[q-5:q-1,q]
            assert s.notna().all()
            est=implied(s,[r[k+c] for c in ["now","next","then"]])
            assert abs(est[0]-r[k])<1e-8
            signs=np.sign(est)
            rows.append(dict(origin=q,axis=k,d0=est[0],d1=est[1],d2=est[2],d3=est[3],
                h1=int(signs[0]!=signs[1]==signs[2]),
                h2=int(signs[0]==signs[1]!=signs[2]==signs[3])))
    return pd.DataFrame(rows)
def compare(z):
    r=metrics(z)
    m=metrics(z,1)
    return {**r,**{"abs_"+k:v for k,v in m.items() if k not in ("first","final","years")}},valid(r) and valid(m)
def direct(z,power):
    err=z[["S","C","U","spf","Sx","Cx"]].sub(z.y,axis=0).abs().pow(power).mean()
    return dict(spf=err.spf,spf_S=1-err.spf/err.S,spf_C=1-err.spf/err.C,spf_U=1-err.spf/err.U,
                over_spf=1-max(err.Sx,err.Cx)/err.spf)
def experiment(f,mechanism,i):
    rows=[]; predictions=[]
    for k,other in [("g","p"),("p","g")]:
        for h in ([1,2] if i==428 else [1]):
            a=f.copy()
            a["direction"]=direction(a[k])
            a["lag"]=a[k].shift()
            a["zero"]=a[k].eq(0).astype(float)
            a["mature"]=a.index+h+1
            extra=[k+v for v in ["now","next","revision"]]
            if i==428:
                a["y"]=reversal(a[k],h)
                s=[k,"direction","zero"]
                c=s+["lag",k+"_recent",k+"_prior"]
            elif i==427:
                a["y"]=a[k+"first"].shift(-1)
                s=[k+"known",k]
                c=s+[other,k+"_recent",other+"_recent"]
            else:
                last=a[k+"known"].diff()
                a["slope"]=last
                a["side"]=np.sign(last)
                dy=a[k+"first"].shift(-1)-a[k+"first"]
                change=dy*last
                a["y"]=change.lt(0).astype(float).where(change.notna()&last.ne(0))
                s=["slope","side"]
                c=s+[k,other,k+"_recent",other+"_recent"]
            a=a[a.mature<=pd.Period("2026Q3")]
            z=rolling(a,s,c,extra,40,i!=427)
            if i==427:
                z["spf"]=a[k+"next"].loc[z.origin].values
                r,ok=compare(z)
                for suffix,p in [("",2),("abs_",1)]:
                    vals=direct(z,p)
                    ok=ok and vals["over_spf"]>0
                    r.update({suffix+key:v for key,v in vals.items()})
            else:
                r=metrics(z)
                r["events"]=int(z.y.sum())
                ok=valid(r) and min(z.y.sum(),len(z)-z.y.sum())>=15
                if i==428:
                    z["mechanical"]=mechanism[mechanism.axis.eq(k)].set_index("origin")["h"+str(h)].loc[z.origin].values
                    r.update(tp=int((z.y*z.mechanical).sum()),fp=int(((1-z.y)*z.mechanical).sum()),
                             fn=int((z.y*(1-z.mechanical)).sum()),tn=int(((1-z.y)*(1-z.mechanical)).sum()))
            ok=bool(ok and len(z)>=60)
            predictions.append(z.assign(axis=k,h=h))
            rows.append(dict(id=k+"-"+str(h),asset="US_"+k,n=len(z),skill=r["C_gain"],pass_screen=ok,
                outcome="EXPLORATORY" if ok else "REJECTED",**r))
    scores=pd.DataFrame(rows)
    out(scores,f"r{i}/scores.csv")
    out(pd.concat(predictions,ignore_index=True),f"r{i}/predictions.csv")
    print(i,scores[["id","n","S_gain","C_gain","C_trim","C_ex","C_year","outcome"]].to_string(index=False))
if __name__=="__main__":
    f=survey()
    z=mechanical(f)
    out(z,"r426/paths.csv")
    cols=[k+x for k in "gp" for x in ("now","next","then","known","revision")]
    out(pd.DataFrame([dict(field=k,n=f[k].count(),first=f[k].first_valid_index(),last=f[k].last_valid_index()) for k in cols]),"r426/support.csv")
    for i in [427,428,429]:experiment(f,z,i)

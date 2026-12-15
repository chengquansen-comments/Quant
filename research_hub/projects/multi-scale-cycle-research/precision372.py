from response368 import report,pd,np,Path,write,sources
from early315 import ROOT,read,json,hashlib
def paired():
    t=pd.read_csv("r370/releases.csv")
    raw=pd.read_csv("r156/releases.csv",parse_dates=["day"])
    b=t.merge(raw,on="url",validate="1:1").set_index("day").sort_index()
    v=report()[-1]
    a=sources()
    assert b.index.isin(a.index).all() and b.index.isin(v.index).all()
    z=a.loc[b.index,["signed"]].copy()
    comparisons=[]
    for key in ["headline","core"]:
        forecast=v.loc[b.index,key]
        observed=b[key]
        diff=v.loc[b.index,key+"_error"]
        z[key+"_exact"]=diff
        z[key+"_release"]=observed-forecast
        z[key+"_both"]=observed-forecast.round(1)
        comparisons.append(dict(metric=key,n=len(z),equal=int(((forecast+diff).round(1)==observed).sum()),
            flips=int((diff*z[key+"_release"]<0).sum()),ties=int(z[key+"_both"].eq(0).sum())))
    x=[]
    for page in read(ROOT/"manifest.json")["pages"]:
        source=(ROOT/page["path"]).read_bytes()
        assert hashlib.sha256(source).hexdigest()==page["sha256"]
        x.extend(json.loads(source)["bars"]["SOXS"])
    g=pd.DataFrame(x).drop_duplicates()
    g.index=pd.to_datetime(g.t,utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    assert g.index.is_unique
    def field(minute,col):
        d=g.reindex(b.index+pd.Timedelta(minutes=minute))
        return d[col].where(d.n.gt(0)&d.c.between(d.l,d.h)&d.o.between(d.l,d.h)).values
    for label,lo,hi in [("news",field(495,"c"),field(510,"c")),("bar",field(510,"o"),field(510,"c")),
        ("after",field(510,"c"),field(525,"c")),("preopen",field(525,"c"),field(570,"o")),
        ("regular",field(570,"o"),field(585,"c"))]:
        z[label]=np.log(hi/lo)
    assert np.sign(z.signed).equals(np.sign(z.news))
    return z,pd.DataFrame(comparisons)
def outcomes(z,fields,prices):
    rows=[]
    for era,g in [("early",z.loc[:"2024"]),("late",z.loc["2025":])]:
        for key in fields:
            for p in prices:
                a=g[[key,p]].dropna()
                b=a.drop(a[key].abs().nlargest(2).index)
                same=(a[key]*a[p])
                rows.append(dict(era=era,field=key,segment=p,n=len(a),above=a[key].gt(0).sum(),below=a[key].lt(0).sum(),
                    exact=a[key].eq(0).sum(),aligned=same.gt(0).sum(),opposite=same.lt(0).sum(),corr=a[key].corr(a[p]),
                    trimmed=b[key].corr(b[p]),positive_mean_bps=a.loc[a[key]>0,p].mean()*1e4,negative_mean_bps=a.loc[a[key]<0,p].mean()*1e4))
    return pd.DataFrame(rows)
if __name__=="__main__":
    z,b=paired()
    z.to_csv(".local/r372.csv",index_label="day")
    write(b,"r370/checks.csv")
    a=outcomes(z,[k for k in z if "_" in k],["signed","bar"])
    write(a,"r371/precision.csv")
    c=outcomes(z,["core_release","headline_release"],["news","after","preopen","regular"])
    write(c,"r372/windows.csv")
    print(b.to_string(index=False))
    print(a[a.segment.eq("signed")&a.field.str.startswith("core")].round(4).to_string(index=False))
    print(c[c.field=="core_release"][["era","segment","n","aligned","opposite","corr","trimmed"]].round(3).to_string(index=False))

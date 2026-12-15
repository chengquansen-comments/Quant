"""Reconstruct month-end information, retain archive differences."""
from turn422 import frames,leads,direction,out,support,pd,np,json,hashlib,Path
from mdget430 import routes,root,re
from update import put
from zipfile import ZipFile
import io
rates=["AAA","BAA","FEDFUNDS","GS10","TB3MS"]
def archives():
    f=Path("r432/archives.json")
    f.parent.mkdir(exist_ok=True)
    files=list(routes())+["ff5.zip","ff49.zip"]
    hashes={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in files}
    if f.exists():assert json.loads(f.read_bytes())==hashes
    else:put(f,hashes)
    pages={}
    for i,name in enumerate(files[:2]):
        z=ZipFile(root/name)
        for n in z.namelist():
            if not n.endswith(".csv"):continue
            y,m=re.search(r"(\d{4})[-m](\d{2})\.csv$",n).groups()
            date=pd.Period(y+"-"+m,freq="M")
            assert date not in pages
            pages[date]=(z,n,"historical" if i==0 else "published")
    assert sorted(pages)==list(pd.period_range("1999-08","2025-12",freq="M"))
    return pages
def monthly(v,meta,cols=rates):
    z,n,tag=meta
    raw=z.read(n)
    x=pd.read_csv(io.BytesIO(raw),skiprows=[1],encoding="latin1",usecols=lambda c:c.strip() in cols+["sasdate"])
    x.columns=x.columns.str.strip()
    dates=pd.to_datetime(x.pop("sasdate"),format="%m/%d/%Y").dt.to_period("M")
    x.index=pd.PeriodIndex(dates)
    x=x[x.index.notna()]
    assert x.index.is_unique and x.index.is_monotonic_increasing
    x=x.apply(pd.to_numeric,errors="coerce")
    return x.loc[:v-1],dict(vintage=v,mode=tag,path=n,sha256=hashlib.sha256(raw).hexdigest())
def build():
    rows=[]; audit=[]
    for v,page in sorted(archives().items()):
        if v.month not in (2,5,8,11):continue
        q=v.asfreq("Q")
        end=v-1
        x,meta=monthly(v,page)
        a=x.reindex([end-3,end])[rates]
        status="complete" if a.notna().all().all() else "missing"
        audit.append(dict(q=q,**meta,status=status,end=end,start=end-3,fields=" ".join(a.columns[a.isna().any()])))
        if status=="missing":continue
        before,now=a.iloc[0],a.iloc[1]
        diff=now-before
        rows.append(dict(q=q,mode=meta["mode"],level_m=now.FEDFUNDS,level_c=now.BAA-now.AAA,
                  m=diff.FEDFUNDS,c=diff.BAA-diff.AAA,slope=now.GS10-now.TB3MS,ten=now.GS10))
    out(pd.DataFrame(audit),"r432/registry.csv")
    x=pd.DataFrame(rows).set_index("q").reindex(pd.period_range("1999Q3","2025Q4",freq="Q"))
    x[["m","c"]]=x[["m","c"]].round(9)
    return x.join(frames()[1])
def audit(x):
    z=x.join(frames()[0][["policy","supply","short","demand"]])
    records=[]
    for name,d in [("all",z),("historical",z[z["mode"]=="historical"]),("published",z[z["mode"]=="published"])]:
        for l,r in [("m","policy"),("c","supply"),("c","demand"),("m","short"),("m","c"),("c","level_c")]:
            b=d[[l,r]].dropna()
            if b.empty:continue
            signs=b[l]*b[r]
            variable=b.nunique().min()>1
            records.append(dict(sample=name,source=l,target=r,n=len(b),corr=b[l].corr(b[r]) if variable else None,rank=b[l].rank().corr(b[r].rank()) if variable else None,
                    same=signs.gt(0).sum(),opposite=signs.lt(0).sum(),zero=signs.eq(0).sum()))
    out(pd.DataFrame(records),"r432/links.csv")
    out(support(x,["m","c"]),"r432/support.csv")
    out(leads(x,["g","p","m","c"]),"r432/leads.csv")
    out(leads(x.loc["2015Q1":],["g","p","m","c"]),"r432/published.csv")
if __name__=="__main__":
    x=build()
    print(x.groupby("mode").size(),x[x.m.isna()].index)
    audit(x)

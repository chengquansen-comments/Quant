"""Monthly panel by release vintage, requiring 1 extra complete month after the filename."""
from md432 import root,archives,monthly,pd,np,Path,hashlib,out,rates
from latest437 import urls
fields=rates+["INDPRO","CPIAUCSL","UNRATE","PAYEMS","PERMIT","AWHMAN","CLAIMSx","BUSLOANS","M2SL","OILPRICEx"]
class Extension:
    def read(self,n):
        return (root/n).read_bytes()
def data():
    pages=archives()
    for name in urls():
        if "rev" in name:continue
        pages[pd.Period(name[:7],"M")]=(Extension(),name,"published")
    index=pd.period_range("1999-08","2026-11",freq="M")
    assert set(index)-set(pages)=={pd.Period("2026-08")}
    reports=[];values=[]
    for v,meta in sorted(pages.items()):
        a,r=monthly(v,meta,fields)
        a=a.reindex(columns=fields)
        assert a.index.max()<=v-1
        w=a.reindex([v-j for j in [1,4,7]])
        now,prior,older=w.iloc[0],w.iloc[1],w.iloc[2]
        reports.append(dict(known=v+1,end=v-1,**r,missing=" ".join(w.columns[w.isna().any()])))
        entry=dict(known=v+1,vintage=v,end=v-1,mode=meta[-1])
        for k,t in [("ip","INDPRO"),("infl","CPIAUCSL"),("jobs","PAYEMS"),("permit","PERMIT"),
                          ("claims","CLAIMSx"),("loans","BUSLOANS"),("money","M2SL"),("oil","OILPRICEx")]:
            x=w[t]
            assert x.dropna().gt(0).all()
            entry[k]=np.log(x.iloc[0]/x.iloc[1])*100
            entry[k+"_old"]=np.log(x.iloc[1]/x.iloc[2])*100
        entry.update(funds=now.FEDFUNDS,spread=now.BAA-now.AAA,slope=now.GS10-now.TB3MS,
             m=now.FEDFUNDS-prior.FEDFUNDS,c=now.BAA-now.AAA-prior.BAA+prior.AAA,
             hours=now.AWHMAN-prior.AWHMAN,u=now.UNRATE-prior.UNRATE,
             ip_level=now.INDPRO,cpi_level=now.CPIAUCSL)
        values.append(entry)
    path=Path("r437/months.csv")
    if path.exists():assert pd.read_csv(path).sha256.tolist()==[r["sha256"] for r in reports]
    out(pd.DataFrame(reports),path)
    a=pd.DataFrame(values).set_index("known").reindex(index+1)
    a[["c","m","hours","u"]]=a[["c","m","hours","u"]].round(9)
    return a
def summary(a):
    records=[]
    for k in ["ip","infl","jobs","m","c","slope","permit","hours","claims","loans","money","oil"]:
        for label,g in [("all",a),("published",a.loc["2015-02":])]:
            s=g[k]
            for sign in [-1,0,1]:
                match=np.sign(s)==sign
                records.append(dict(sample=label,key=k,sign=sign,total=len(g),n=s.count(),missing=s.isna().sum(),
                    count=match.sum(),runs=(match&~match.shift(fill_value=False)).sum(),years=g[match].index.year.nunique()))
    return pd.DataFrame(records)
if __name__=="__main__":
    a=data()
    s=summary(a)
    out(s,"r437/support.csv")
    a.to_csv(".local/m437.csv",lineterminator="\n")
    print(s[(s["sample"]=="all")&(s.sign==-1)].to_string(index=False))
    print(a.tail(3)[["vintage","end","ip","infl","m","c","jobs","permit","claims"]])

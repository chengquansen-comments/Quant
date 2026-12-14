from signals21 import pd,np,Path,lock,prices,frame,write,json
from participation24 import score
import urllib.request
def get(key):
    file=Path(".local",key+"59.json")
    group="secured" if key=="sofr" else "unsecured"
    if not file.exists():
        url=f"https://markets.newyorkfed.org/api/rates/{group}/{key}/search.json?startDate=2018-04-01&endDate=2026-10-21&type=rate"
        file.write_bytes(urllib.request.urlopen(url,timeout=30).read())
    a=pd.DataFrame(json.loads(file.read_bytes())["refRates"]).sort_values("effectiveDate")
    a.index=pd.to_datetime(a.effectiveDate)
    assert a.index.is_unique and a.type.eq(key.upper()).all()
    a[key+"_next"]=a.index.to_series().shift(-1)
    b=a[a.revisionIndicator.eq("")&a.footnoteId.isna()].copy()
    b[key]=b.percentRate
    cols=[key,key+"_next"]
    if key=="effr":
        b["control"]=100*(b.effr-(b.targetRateFrom+b.targetRateTo)/2)
        cols.append("control")
    print(key,len(a),len(b))
    return b[cols]
def align():
    x=get("sofr").join(get("effr"),how="inner").dropna()
    us=prices["SOXS"].index
    x["wedge"]=100*(x.sofr-x.effr)
    x["feature"]=np.arcsinh(x.wedge)
    x["month_end"]=~x.index.to_period("M").duplicated(keep="last")
    publication=x[["sofr_next","effr_next"]].max(axis=1)
    assert (publication>x.index).all()
    j=us.searchsorted(publication,side="right")+2
    x["known"]=[us[i] if i<len(us) else pd.NaT for i in j]
    lock(x[["sofr","effr","control","wedge","known"]],"r59/input.json")
    g=x.groupby([x.index.year.rename("year"),"month_end"]).wedge
    write(g.agg(n="size",low="min",high="max",median="median",positive=lambda a:(a>0).sum(),
                negative=lambda a:(a<0).sum()).reset_index(),"r59/coverage.csv")
    print("common",len(x),"eligible",x.known.count(),"largest",x.wedge.abs().nlargest(4))
    a=x.dropna().reset_index(names="source_day").drop_duplicates("known",keep="last").set_index("known")
    assert a.index.is_monotonic_increasing and (a.source_day<a.index).all()
    return a
if __name__=="__main__":
    for name in ("r59","r60"):
        Path(name).mkdir(exist_ok=True)
    x=align()
    items=[]
    frames={}
    for k in ["SOXS","BTCUSDT","ETHUSDT"]:
        g=x.reindex(prices[k].index,method="ffill",tolerance=pd.Timedelta(days=4))
        frames[k]=g
        items.append((k,g.feature,g.control,None,"2024"))
    score("r60",items)
    s=pd.read_csv("r60/scores.csv")
    for i,k in enumerate(s.asset):
        z=pd.read_csv(".local/r60-"+k+".csv",index_col=0,parse_dates=[0])
        g=frames[k].loc[z.index]
        assert g.source_day.notna().all()
        m=g.source_day.dt.to_period("M")==pd.Period("2019-09")
        e=g.month_end.astype(bool)
        for name,drop in [("sep19",m),("month_end",e),("either",m|e)]:
            a=z[~drop]
            skill=1-(a.y-a.X).pow(2).sum()/(a.y-a.B).pow(2).sum()
            s.loc[i,name+"_omitted"]=int(drop.sum())
            s.loc[i,name+"_skill"]=skill
            if skill<=0:
                s.loc[i,"pass_screen"]=False
                if s.loc[i,"outcome"]=="EXPLORATORY":
                    s.loc[i,"outcome"]="REJECTED"
    write(s,"r60/scores.csv")
    print(s[["asset","sep19_omitted","month_end_omitted","either_skill","outcome"]].to_string(index=False))

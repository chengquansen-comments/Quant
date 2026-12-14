from direct import direct,pd,np,prices,Path,hashlib
from signals21 import write
from update import read,put
from volume236 import separate
import xml.etree.ElementTree as et
urls={"SOXX":"https://www.blackrock.com/varnish-api/blk-one01-product-data/product-data/api/v1/get-fund-document?appSubType=ISHARES&appType=PRODUCT_PAGE&component=fundDownload&locale=en_US&portfolioId=239705&targetSite=us-ishares&userType=individual",
    **{k:f"https://accounts.profunds.com/etfdata/ByFund/{k}-historical_nav.csv" for k in ["USD","SSG"]}}
def sources():
    ix=prices["SOXX"].index
    assets=pd.DataFrame(index=ix)
    stats=[]
    docs={}
    for k,u in urls.items():
        f=Path(".local")/("soxx256.xls" if k=="SOXX" else k+"256.csv")
        b=f.read_bytes()
        docs[k]=dict(url=u,sha=hashlib.sha256(b).hexdigest())
        if k=="SOXX":
            h=b.split(b'<ss:Worksheet ss:Name="Historical">')[1].split(b'</ss:Worksheet>')[0]
            tree=et.fromstring(b'<ss:Worksheet xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">'+h+b'</ss:Worksheet>')
            rows=[[v.text for v in r.findall(".//{*}Data")] for r in tree.findall(".//{*}Row")]
            assert rows[0]==["As Of","NAV per Share","Ex-Dividends","Shares Outstanding"]
            d=pd.DataFrame(rows[1:],columns=rows[0])
            d.index=pd.to_datetime(d.pop("As Of"),format="%b %d, %Y")
        else:
            d=pd.read_csv(f,index_col=0,parse_dates=[0])
            assert d.Ticker.eq(k).all()
        assert d.index.is_unique
        a=d.sort_index().loc[ix[0]:ix[-1]]
        r=a.reindex(ix)
        rec=dict(asset=k,rows=len(a),off_session=len(a)-len(a.index.intersection(ix)),missing=len(ix.difference(a.index)))
        if k=="SOXX":
            x=pd.to_numeric(r["Shares Outstanding"],errors="coerce")
            nav=pd.to_numeric(r["NAV per Share"],errors="coerce")
            assert nav.gt(0).all()
            rec["split_ratio"]=x.loc["2024-03-07"]/x.loc["2024-03-06"]
        else:
            assert r.NAV.gt(0).all()
            x=r["Assets Under Management"]/r.NAV
            rounded=r["Shares Outstanding (000)"]*1000
            previous=(r["Prior NAV"]/r.NAV.shift()-1).abs()
            rec.update(prior_max_bps=previous.max()*10000,prior_gt_one_bp=previous.gt(1e-4).sum(),
                prior_worst=str(previous.idxmax().date()) if previous.max() else None,
                rounding_abs=(x-rounded).abs().max(),rounding_rel=((x-rounded)/x).abs().max(),
                five_hidden=(rounded.diff(5).eq(0)&np.log(x).diff(5).abs().gt(1e-6)).sum())
        assert x.gt(0).all()
        assets[k]=np.log(x)
        dx=assets[k].diff()
        active=dx.abs().gt(1e-6)
        group=active.cumsum()
        rec.update(changes=active.sum(),max_unchanged=(~active).groupby(group).sum().max(),
            peak=dx.abs().max(),peak_date=str(dx.abs().idxmax().date()))
        stats.append(rec)
    path=Path("r256/inputs.json")
    if path.exists():assert read(path)==docs
    else:put(path,docs)
    return assets,pd.DataFrame(stats)
def factors():
    x,stats=sources()
    d=x.diff(5)
    change=d.index.to_series().eq(pd.Timestamp("2024-03-07")).rolling(5).sum().gt(0)
    d=d.mask(change,axis=0)
    r=np.log(prices["SOXX"]).diff(5)
    f=pd.DataFrame(dict(fund=d.SOXX,pair=d.SSG-d.USD,common=(d.SSG+d.USD)*.5,
        ret=r,absolute=r.abs())).shift(2)
    return f,stats
if __name__=="__main__":
    Path("r256").mkdir(exist_ok=True)
    f,s=factors()
    write(s,"r256/units.csv")
    f["y"]=direct()[0]
    f["end"]=prices["SOXX"].index.to_series().shift(-5)
    a=f[f.end<"2023"].dropna()
    rows=[]
    for key in ("fund","pair"):
        for scope,z in [("all",a),("separated",separate(a))]:
            for year,g in z.groupby(z.index.year):
                for sign,v in g.groupby(np.sign(g[key].where(g[key].abs()>1e-6,0))):
                    rows.append(dict(signal=key,scope=scope,year=year,sign=sign,n=len(v),events=v.y.sum()))
    b=pd.DataFrame(rows)
    write(b,"r256/support.csv")
    print(s.to_string(index=False),b[b.scope=="separated"].groupby(["signal","sign"])[["n","events"]].sum(),sep="\n")

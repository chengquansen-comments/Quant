from flow144 import ROOT,connect,pd,np,Path,write,gzip,hashlib,json,lock,prices
from participation24 import score
from clock51 import matrix
def feature(include_source=False,include_paths=False):
    d=connect("bars")
    a=d.sql("""select symbol,open_time,close_time,close,quote_volume,raw_ref from bars where market='spot'
      and source='binance' and adjustment='raw' and interval='1d' and quality='PASS'
      and symbol like '%USDT' and session>='2018-10-01' and session<'2026-01-01'
      order by symbol,open_time""").df()
    assert a.close_time.sub(a.open_time).eq(86400000-1).all()
    assert not a.duplicated(["symbol","open_time"]).any()
    if include_paths:
        quote_buy=np.zeros(len(a))
    counts=np.full(len(a),-1,dtype=np.int64)
    sums=hashlib.sha256()
    for ref,g in a.groupby("raw_ref"):
        path=ROOT/ref
        data=path.read_bytes()
        if path.suffix==".gz":
            data=gzip.decompress(data)
        sha=hashlib.sha256(data).hexdigest()
        assert sha==path.name.split(".")[0]
        sums.update(bytes.fromhex(sha))
        b=json.loads(data)
        request=b["request"]
        if "symbol" in request:
            sym=request["symbol"]
        else:
            from urllib.parse import unquote,urlparse
            folder,interval,name=unquote(urlparse(request["archive_url"]).path).rsplit("/",2)
            sym=folder.split("/")[-1]
            assert interval=="1d" and name.startswith(sym+"-1d-")
        assert g.symbol.eq(sym).all()
        raw={row[0]:row for row in b["payload"]}
        assert len(raw)==len(b["payload"])
        for r in g.itertuples():
            v=raw[r.open_time]
            assert len(v)==12 and v[6]==r.close_time and float(v[4])==r.close
            assert abs(float(v[7])-r.quote_volume)<=max(1e-8,1e-12*r.quote_volume)
            counts[r.Index]=int(v[8])
            if include_paths:
                assert 0<=float(v[10])<=r.quote_volume
                quote_buy[r.Index]=float(v[10])
    assert counts.min()>=0
    if include_paths:
        a["buy"]=quote_buy
    a["n"]=counts
    a["day"]=pd.to_datetime(a.open_time,unit="ms")
    assert a.day.eq(a.day.dt.normalize()).all()
    a=a[(a.n>0)&(a.quote_volume>0)]
    def wide(k):
        return a.pivot(index="day",columns="symbol",values=k).sort_index(axis=1).reindex(pd.date_range("2018-10-01","2025-12-31"))
    n=wide("n")
    q=wide("quote_volume")
    good=n.rolling(28).count().eq(28)
    total=good.sum(axis=1)
    majors=["BTCUSDT","ETHUSDT"]
    use=good[majors].all(axis=1)&total.ge(20)
    rec={}
    for name,x in [("count",n),("value",q)]:
        g=x.where(good)
        alt=g.drop(columns=majors)
        lead=g[majors].sum(axis=1,min_count=2)
        other=alt.sum(axis=1,min_count=1)
        rec[name+"_share"]=(other/(other+lead)).where(use)
        rec[name+"_top"]=(alt.max(axis=1)/other).where(use)
        rec[name]=np.log(other/lead).where(use).diff(28)
    z=pd.DataFrame(rec).assign(products=total)
    lock(z,"r150/input.json")
    manifest=dict(pages=a.raw_ref.nunique(),rows=len(counts),universe=len(n.columns),combined_sha=sums.hexdigest())
    p=Path("r150/sources.json")
    if p.exists():
        assert json.loads(p.read_bytes())==manifest
    p.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf8")
    print(manifest)
    w=z.dropna()
    summary=w.groupby(w.index.year).agg(n=("count","size"),products_min=("products","min"),products_max=("products","max"),
        transactions=("count_share","median"),notional=("value_share","median"),one_pair_max=("count_top","max"),
        top_value=("value_top","max"))
    print(summary.to_string())
    write(summary.rename_axis("year").reset_index(),"r150/coverage.csv")
    z.index+=pd.Timedelta(days=1)
    if include_paths:
        return wide("close"),q,wide("buy"),good
    if include_source:
        return z,n,q,good
    return z
if __name__=="__main__":
    for folder in ("r150","r151"):
        Path(folder).mkdir(exist_ok=True)
    f=feature()
    matrix()
    prices["BTCETHUSDT"]=prices["BTCUSDT"]/prices["ETHUSDT"]
    cases=[(k,f["count"],f.value,None,"2024" if k=="BTCETHUSDT" else "2025-09-05")
        for k in ["BTCETHUSDT","Z2ALTUSDT","RATIOUSDT"]]
    score("r151",cases)
    p="r151/scores.csv"
    out=pd.read_csv(p)
    mask=out.asset.isin(["BTCETHUSDT","RATIOUSDT"])&out.X.ge(.25)
    out.loc[mask,"pass_screen"]=False
    out.loc[mask&out.outcome.eq("EXPLORATORY"),"outcome"]="REJECTED"
    write(out,p)
    print(out[["asset","X","control","outcome"]].to_string(index=False))

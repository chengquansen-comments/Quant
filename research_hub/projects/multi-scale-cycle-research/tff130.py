from participation24 import pd,np,prices,Path,score,write,lock,json
import urllib.request,urllib.parse
CODES={"133741":"BTCUSDT","146021":"ETHUSDT","209742":"SOXS"}
fields=["report_date_as_yyyy_mm_dd","contract_market_name","cftc_contract_market_code","open_interest_all",
    "asset_mgr_positions_long","asset_mgr_positions_short","lev_money_positions_long","lev_money_positions_short",
    "tot_rept_positions_long_all","tot_rept_positions_short","nonrept_positions_long_all","nonrept_positions_short_all"]
def get():
    p=Path(".local/tff130.json")
    if not p.exists():
        args={"$select":",".join(fields),"$where":"cftc_contract_market_code in ('133741','146021','209742') "
              "AND report_date_as_yyyy_mm_dd >= '2016-01-01T00:00:00' AND report_date_as_yyyy_mm_dd < '2025-09-01T00:00:00'",
              "$limit":5000,"$order":"cftc_contract_market_code,report_date_as_yyyy_mm_dd"}
        url="https://publicreporting.cftc.gov/resource/gpe5-46if.json?"+urllib.parse.urlencode(args)
        body=urllib.request.urlopen(url,timeout=30).read()
        assert len(json.loads(body))<5000
        p.write_bytes(body)
    a=pd.DataFrame(json.loads(p.read_bytes()))
    a["observed"]=pd.to_datetime(a[fields[0]])
    assert not a.duplicated(["observed",fields[2]]).any()
    for k in fields[3:]:
        a[k]=pd.to_numeric(a[k])
    return a
def assemble(a,key):
    k=CODES[key]
    g=a[a[fields[2]]==key].set_index("observed").sort_index()
    assert g.contract_market_name.nunique()==1 and len(g)>0
    z=g[fields[3:]].copy()
    lock(z,"r129/"+k+".json")
    valid=z.ge(0).all(axis=1)&(z.open_interest_all>0)
    valid&=(z.tot_rept_positions_long_all+z.nonrept_positions_long_all).eq(z.open_interest_all)
    valid&=(z.tot_rept_positions_short+z.nonrept_positions_short_all).eq(z.open_interest_all)
    delay=z.index.to_period("M")
    mask=((delay>="2018-12")&(delay<="2019-03"))|((delay>="2023-01")&(delay<="2023-03"))
    v=z[valid&~mask&(z.index.dayofweek==1)]
    before_market=int((v.index+pd.Timedelta(days=10)<prices[k].index.min()).sum())
    v=v[v.index+pd.Timedelta(days=10)>=prices[k].index.min()]
    lev=(v.lev_money_positions_long-v.lev_money_positions_short)/v.open_interest_all
    mgr=(v.asset_mgr_positions_long-v.asset_mgr_positions_short)/v.open_interest_all
    assert lev.abs().le(1).all() and mgr.abs().le(1).all()
    ix=prices[k].index
    first=ix.searchsorted(v.index+pd.Timedelta(days=10))
    known=pd.DataFrame(dict(source=v.index,x=lev.values,control=mgr.values),index=ix[first])
    assert known.index.is_unique and (known.index-known.source).dt.days.ge(10).all()
    f=known.reindex(ix,method="ffill",tolerance=pd.Timedelta(days=6))
    record=dict(asset=k,contract=key,first=g.index.min().date(),last=g.index.max().date(),n=len(g),invalid=int((~valid).sum()),
        other_weekday=int((g.index.dayofweek!=1).sum()),excluded_periods=int(mask.sum()),before_market=before_market,eligible=len(v),
        positive=int(lev.gt(0).sum()),negative=int(lev.lt(0).sum()),median=lev.median(),first_eligible=known.index.min().date())
    return (k,f.x,f.control,known.index,"2025-09-01"),record
if __name__=="__main__":
    for folder in ("r129","r130"):
        Path(folder).mkdir(exist_ok=True)
    cases=[]
    records=[]
    a=get()
    for code in CODES:
        c,r=assemble(a,code)
        cases.append(c)
        records.append(r)
    out=pd.DataFrame(records)
    write(out,"r129/sources.csv")
    print(out.to_string(index=False))
    score("r130",cases)

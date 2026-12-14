from participation24 import score,prices,pd,np,write,Path,lock,connect

def feature(k,d):
    us=prices["SOXX"].index
    src=pd.read_csv(".local/"+k+"148.csv")
    src.index=pd.to_datetime(src.pop("day"),format="%d %b %Y")
    src=src.sort_index().loc[:us.max()]
    assert src.index.is_unique
    lock(src,"r148/"+k+".json")
    starts=us[us>=src.index.min()]
    f=src.reindex(starts)
    delta=(f["sum"]-f.total).abs()
    valid=f["items"].gt(0)&delta.le((f["items"]+1)*.05+1e-8)
    q=d.sql(f"""select session,quote_volume from bars where source='binance' and interval='1d'
            and market='spot' and adjustment='raw' and quality='PASS' and symbol='{k}USDT' order by session""").df()
    q.index=pd.to_datetime(q.session)
    v=q.quote_volume.reindex(starts)/1e6
    control=np.log(v.rolling(5).mean()/v.shift(5).rolling(20).mean())
    x=f.total.where(valid).rolling(5).sum()/v.rolling(5).sum()
    a=pd.DataFrame(dict(x=x,control=control)).shift(3)
    info=dict(asset=k,source_rows=len(src),first=str(src.index[0].date()),last=str(src.index[-1].date()),
        non_session=int((~src.index.isin(us)).sum()),missing=int(f["items"].isna().sum()),empty=int(f["items"].eq(0).sum()),
        out_of_tolerance=int((f["items"].gt(0)&~valid).sum()),valid=int(valid.sum()),usable_dates=len(a.dropna()),
        first_available=str(a.dropna().index.min().date()))
    # Do not skip an intervening session whose input is incomplete.
    g=a.reindex(prices[k+"USDT"].index,method="ffill",tolerance=pd.Timedelta(days=4))
    return g,info
if __name__=="__main__":
    for k in ("r148","r149"):
        Path(k).mkdir(exist_ok=True)
    d=connect("bars")
    b,x=feature("BTC",d)
    e,y=feature("ETH",d)
    print(x,y)
    write(pd.DataFrame([x,y]),"r148/coverage.csv")
    prices["BTCETHUSDT"]=prices["BTCUSDT"]/prices["ETHUSDT"]
    score("r149",[(k,z.x,z.control,None,"2026-10-22") for k,z in [
        ("BTCUSDT",b),("ETHUSDT",e),("BTCETHUSDT",b-e)]])
    result=pd.read_csv("r149/scores.csv")
    assert result.outcome.eq("BLOCKED").all()

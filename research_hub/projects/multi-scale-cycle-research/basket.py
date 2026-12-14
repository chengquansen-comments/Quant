from screen import *

def run_basket():
    p=Path(".local/basket.csv")
    assert hashlib.sha256(p.read_bytes()).hexdigest()==json.loads(Path("basket.json").read_bytes())["panel_sha"]
    q=pd.read_csv(p,parse_dates=["day"],index_col="day")
    assert q.index.equals(pd.date_range("2021-09-01","2026-12-04"))
    seam=pd.Timestamp("2025-09-04")
    alts=q[["eth","sol","hype"]]
    assert alts.hype.first_valid_index()==seam
    assert q[["btc","eth","sol","basket"]].gt(0).all().all()
    assert alts.hype.loc[seam:].gt(0).all()
    r=np.log(alts).diff()
    assert np.allclose(np.log(q.basket).diff().dropna(),r.mean(axis=1).dropna(),rtol=0,atol=1e-12)
    lead=np.log(alts).diff(7).sub(np.log(q.btc).diff(7),axis=0)
    breadth=lead.gt(0).where(lead.notna()).mean(axis=1).astype(float)
    breadth=breadth.mask((q.index>seam)&(q.index<seam+7*day))
    trend=np.log(q.btc).diff(21)
    prices.update(BTC20USDT=q.btc,Z2ALTUSDT=q.basket,RATIOUSDT=q.btc/q.basket)
    rows,years=[],[]
    for k,symbol,x in [("breadth","BTC20USDT",breadth),("btc_trend","Z2ALTUSDT",trend),("lead_direction","RATIOUSDT",trend)]:
        df,h=panel(symbol,x)
        if k=="lead_direction":
            c=prices[symbol]
            df["y"]=(c.shift(-h)>c).astype(float).where(df.end.notna())
        z=walk(df,stop="2025-09-05")
        assert z.end.max()<=seam
        z.to_csv(".local/r05-"+k+".csv",lineterminator="\n")
        a,annual=metrics(z)
        rows.append(dict(id=k,asset=symbol,h=h,**a))
        years.append(annual.rename(k))
    Path("r05").mkdir(exist_ok=True)
    for name,data in [("scores",pd.DataFrame(rows)),("annual",pd.DataFrame(years).rename_axis("id").reset_index())]:
        print(data.to_string(index=False))
        data.to_csv("r05/"+name+".csv",index=False,float_format="%.10g",lineterminator="\n")

if __name__=="__main__":
    run_basket()

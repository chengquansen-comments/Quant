"""FOUNDRY-MACRO 1.1. Two complete close marks inside the published time window are mandatory."""
from weekly541 import assets,pd,np,out
import exchange_calendars as xc
def run():
    a=pd.read_csv("r888/terms.csv",parse_dates=["first","origin"])
    coins,funds=assets()
    ny=xc.get_calendar("XNYS").schedule.loc["2015-01-01":"2026-12-31"]
    outputs=[]
    for k,price in [("SOXX_SPY",funds["SOXX_SPY"]),("BTC",coins["BTC"])]:
        if k=="BTC":
            days=pd.date_range("2015-01-01","2026-12-31")
            closes=days.tz_localize("UTC")+pd.Timedelta(hours=20)
        else:
            days=ny.index.tz_localize(None)
            closes=pd.DatetimeIndex(ny.close)
        r=price.reindex(days)
        for row in a.itertuples():
            i=closes.searchsorted(row.origin,side="right")
            j=closes.searchsorted(row.first)-1
            label="ok"
            if j<=i:label="short"
            elif r.iloc[i:j+1].isna().any():label="no_data"
            y=None
            if label=="ok":
                assert row.origin<closes[i]<closes[j]<row.first
                y=100*(r.iloc[j]-r.iloc[i])
            outputs.append(dict(k=k,month=row.month,start=closes[i],end=closes[j],price_intervals=j-i,
                status=label,y=y,revenue=row.signal,production=row.new,unseen=row.residual))
    z=pd.DataFrame(outputs)
    out(z,"r892/prices.csv")
    out(z.groupby(["k","status"]).size().rename("n").reset_index(),"r892/support.csv")
    rows=[]
    for (k,direction),g in z.dropna().groupby(["k",np.sign(z.revenue)]):
        a=np.sign(g.production)
        b=np.sign(g.y)
        non=[]
        for row in g.itertuples():
            if not non or non[-1]<row.start:non.append(row.end)
        rows.append(dict(k=k,sign=direction,n=len(g),distinct=g.month.nunique(),separate=len(non),years=g.month.str[:4].nunique(),
            all=((a==direction)&(b==direction)).sum(),revenue_price=(b==direction).sum(),
            new_price=(a==b).sum(),unseen_price=(np.sign(g.unseen)==b).sum(),up=(b>0).sum(),
            median=g.y.median(),mean=g.y.mean(),trim=g.y.drop(g.y.nlargest(2).index).mean()))
    out(pd.DataFrame(rows),"r893/agreement.csv")
if __name__=="__main__":run()

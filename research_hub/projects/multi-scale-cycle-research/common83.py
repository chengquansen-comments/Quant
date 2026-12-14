from participation24 import prices,pd,np,Path,connect,write,score,lock
import hashlib

def factors(market):
    d=connect("bars")
    if market=="semi":
        src=d.sql("""select session,symbol,close from bars where source='alpaca' and market='us_equity'
          and symbol in ('ADI','AMD','AVGO','MU','NVDA','ON','TXN') and adjustment='split' and interval='1d'
          and quality='PASS' order by session,symbol""").df().drop_duplicates()
        src["day"]=pd.to_datetime(src.session)
        p=src.pivot(index="day",columns="symbol",values="close").reindex(prices["SOXX"].index)
        lock(p,"r65/input.json")
        n=7
        members=pd.DataFrame(True,index=p.index,columns=p.columns)
        count=p.notna().sum(axis=1)
    else:
        src=d.sql("""select session,symbol,close,quote_volume from bars where source='binance' and market='spot'
            and symbol like '%USDT' and symbol not in ('BTCUSDT','ETHUSDT') and adjustment='raw'
            and interval='1d' and quality='PASS' and quote_volume>0 and close>0 order by session,symbol""").df()
        src["day"]=pd.to_datetime(src.session)
        def wide(key):
            return src.pivot(index="day",columns="symbol",values=key).reindex(prices["BTCUSDT"].index).sort_index(axis=1)
        p=wide("close")
        med=wide("quote_volume").rolling(63).median()
        n=20
        count=med.notna().sum(axis=1)
        members=med.rank(axis=1,method="first",ascending=False)<=n
    r=np.log(p).diff().values
    selected=members.values
    idx=p.index
    previous=set()
    data=[]
    composition=[]
    for i,t in enumerate(idx):
        j=i+int(market=="crypto")
        if i<21 or j>=len(idx) or selected[i].sum()!=n:
            continue
        a=r[i-20:i+1,selected[i]]
        sd=a.std(axis=0,ddof=1)
        if not np.isfinite(a).all() or sd.min()<=0:
            continue
        names=set(p.columns[selected[i]])
        # Sum of standardized returns gives mean off-diagonal correlation.
        x=((a-a.mean(axis=0))/sd).sum(axis=1)
        rho=(x.var(ddof=1)-n)/(n*(n-1))
        assert abs(rho-(np.corrcoef(a.T).sum()-n)/(n*(n-1)))<1e-10
        data.append(dict(day=idx[j],source=t,n=int(count.iloc[i]),entrants=len(names-previous) if previous else np.nan,
             rho=rho,control=sd.mean()))
        composition.append(dict(day=idx[j],names=",".join(sorted(names))))
        previous=names
    f=pd.DataFrame(data).set_index("day")
    comp=pd.DataFrame(composition).set_index("day")
    comp.to_csv(f".local/r82-{market}.csv",lineterminator="\n")
    lock(f.join(comp),"r82/"+market+".json")
    rows=[]
    for year,g in f.groupby(f.index.year):
        symbols=set(",".join(comp.loc[g.index].names).split(","))
        rows.append(dict(market=market,year=year,n=len(g),minimum=g.n.min(),maximum=g.n.max(),
            symbols=len(symbols),replacements=g.entrants.sum(),low=g.rho.min(),high=g.rho.max(),median=g.rho.median()))
    return f,rows

if __name__=="__main__":
    for folder in ["r82","r83"]:
        Path(folder).mkdir(exist_ok=True)
    s,a=factors("semi")
    c,b=factors("crypto")
    write(pd.DataFrame(a+b),"r82/coverage.csv")
    print(b[0],b[-1])
    score("r83",[(k,x.rho,x.control,None,stop) for k,x,stop in [
      ("SOXS",s,"2023"),("SOXX",s,"2024"),("BTCUSDT",c,"2024"),("ETHUSDT",c,"2024")]])

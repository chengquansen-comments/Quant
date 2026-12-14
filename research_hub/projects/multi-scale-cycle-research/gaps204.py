from minute173 import pd,np,Path,archive,hashlib,zipfile,io,connect,local,lock,folder,write
from collections import Counter
def check(path,start,ref):
    if not path.is_file():
        return {},None
    data=path.read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    checksum=Path(str(path)+".CHECKSUM").read_text().split()
    assert checksum==[digest,path.name]
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.namelist()==[path.stem+".csv"]
        b=z.read(z.namelist()[0])
    a=pd.read_csv(io.BytesIO(b),header=None,skiprows=int(b.startswith(b"open_time")),usecols=[0,1,4,6])
    a.index=pd.to_datetime(a[0],unit="ms")
    a=a[a.index.normalize()==start]
    assert (a[0]%60000==0).all() and (a[6]-a[0]==59999).all()
    duplicate=a.index.duplicated().sum()
    a=a[~a.index.duplicated(keep=False)]
    g=a.reindex(pd.date_range(start,periods=1440,freq="min"))
    complete=g[0].notna().all() and g[[1,4]].gt(0).all().all()
    same=bool(np.isclose(g[4].iloc[-1],ref,rtol=1e-10,atol=1e-8))
    info=dict(sha=digest,duplicate=int(duplicate),missing=int(g[0].isna().sum()),nonpositive=int(g[[1,4]].le(0).any(axis=1).sum()),
        agrees=same,eligible=bool(complete and same and not duplicate))
    return info,g[4]
def audit(k,d):
    x=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
    lock(x,"r174/"+k+".json")
    raw=d.sql(f"""select session,close from bars where source='binance' and market='mark' and interval='1d'
      and symbol='{k}' and quality='PASS' order by session""").df()
    raw.index=pd.to_datetime(raw.session)
    rows=[]
    for day in x[x.rv.isna()].index:
        month=archive(k,day.strftime("%Y-%m"))
        single=folder.parents[1]/"daily"/"markPriceKlines"/k/"1m"/f"{k}-1m-{day.date()}.zip"
        ref=raw.close.loc[day]
        a,m=check(month,day,ref)
        b,s=check(single,day,ref)
        row=dict(asset=k,day=day.date(),**{"monthly_"+n:v for n,v in a.items()},**{"daily_"+n:v for n,v in b.items()})
        if s is not None:
            mask=s.notna()&m.notna()
            row.update(shared=int(mask.sum()),changed_close=int((s[mask]!=m[mask]).sum()))
        rows.append(row)
    return rows
def selection(k):
    r30=pd.read_csv(".local/r30-"+k+".csv",index_col=0,parse_dates=[0])
    r202=pd.read_csv(".local/r202-"+k+".csv",index_col=0,parse_dates=[0])
    x=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
    good=x.rv.rolling(30).count().eq(30)
    possible=x.rv.shift(-1).notna()
    ix=r30.index
    assert r202.index.equals(ix[good.loc[ix]&possible.loc[ix]])
    groups={"fully_observed":good&possible,"missing_target":good&~possible,"missing_input":~good}
    rows=[]
    for name,mask in groups.items():
        g=r30[mask.loc[ix]]
        for b,c in [("C","X"),("HAR","Hplus")]:
            old=(g.y-g[b])**2
            new=(g.y-g[c])**2
            rows.append(dict(asset=k,group=name,model=b,n=len(g),weekends=int(g.weekend.sum()),
                median_log_hl=np.exp(g.y).median(),average_log_hl=np.exp(g.y).mean(),base=old.mean(),new=new.mean(),
                skill=1-new.mean()/old.mean()))
    return rows

if __name__=="__main__":
    for name in ("r203","r204"):
        Path(name).mkdir(exist_ok=True)
    d=connect("bars")
    rows=[]
    sel=[]
    for k in ("BTCUSDT","ETHUSDT"):
        rows+=audit(k,d)
        sel+=selection(k)
    a=pd.DataFrame(rows)
    write(a,"r203/comparison.csv")
    b=pd.DataFrame(sel)
    write(b,"r204/omission.csv")
    print(a.groupby("asset")[["monthly_missing","monthly_duplicate","daily_eligible","changed_close"]].sum())
    print(b[b.model=="C"].to_string(index=False))

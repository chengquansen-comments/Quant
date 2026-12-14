from screen import *
import duckdb

def collect(src):
    path=Path(src)
    m=path/"normalized/manifest.json"
    meta=json.loads(Path("snapshot.json").read_bytes())
    assert hashlib.sha256(m.read_bytes()).hexdigest()==meta["manifest_sha256"]
    db=duckdb.connect(config={"threads":3})
    db.read_parquet([str(path/x.replace(chr(92),"/")) for x in json.loads(m.read_bytes())["files"]["bars"]]).create_view("b")
    df=db.sql("""select symbol,session as day,high,low,close,available_at from b where interval='1d'
    and quality='PASS' and ((source='binance' and market='spot' and adjustment='raw' and symbol in ('BTCUSDT','ETHUSDT'))
    or (source='alpaca' and market='us_equity' and adjustment='split' and symbol in ('SOXX','SMH')))
    order by symbol,session,available_at""").df()
    df.day=pd.to_datetime(df.day)
    df=df.drop_duplicates(["symbol","day"])
    assert (df.low>0).all() and df.close.between(df.low,df.high).all()
    check=df.merge(bars,on=["symbol","day","available_at"],validate="1:1")
    assert len(check)==len(df) and np.allclose(check.close_x,check.close_y)
    p=Path(".local/range.csv")
    data=df.to_csv(index=False,lineterminator="\n").encode()
    sha=hashlib.sha256(data).hexdigest()
    lock=Path("range.sha256")
    if lock.exists():
        assert sha==lock.read_text().strip()
    else:
        lock.write_text(sha+"\n")
    p.write_bytes(data)

def three(n=5):
    p=Path(".local/range.csv")
    assert hashlib.sha256(p.read_bytes()).hexdigest()==Path("range.sha256").read_text().strip()
    df=pd.read_csv(p,parse_dates=["day"])
    out={}
    for key,g in df.groupby("symbol"):
        g=g.set_index("day").reindex(prices[key].index)
        out[key]=(key,(np.log(g.high/g.low).pow(2).rolling(n).mean()/(4*np.log(2)))**.5)
    return out

def rms(symbol,n=5):
    return np.log(prices[symbol]).diff().pow(2).rolling(n).mean()**.5

if __name__=="__main__":
    collect(sys.argv[1])
    run(three(),"r03")
    for key,(symbol,x) in three().items():
        df,_=panel(symbol,x)
        base=df.copy()
        base.x=rms(symbol)
        z=walk(base.loc[df.x.notna()])
        xx=pd.read_csv(".local/r03-"+key+".csv",index_col=0,parse_dates=[0])
        assert z.index.equals(xx.index)
        print(key,1-((xx.X-xx.y)**2).sum()/((z.X-z.y)**2).sum())

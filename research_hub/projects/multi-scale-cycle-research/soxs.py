from screen import *
import duckdb

def extract(src):
    f=Path(src)/"normalized/manifest.json"
    assert hashlib.sha256(f.read_bytes()).hexdigest()==json.loads(Path("snapshot.json").read_bytes())["manifest_sha256"]
    db=duckdb.connect(config={"threads":3})
    db.read_parquet([str(Path(src)/s.replace(chr(92),"/")) for s in json.loads(f.read_bytes())["files"]["bars"]]).create_view("b")
    df=db.sql("""select session as day,high,close from b where interval='1d' and symbol='SOXS'
            and source='alpaca' and market='us_equity' and adjustment='split' and quality='PASS'
            qualify row_number() over(partition by session order by available_at)=1 order by session""").df()
    df.day=pd.to_datetime(df.day)
    df=df.set_index("day")
    assert df.index.equals(prices["SOXS"].index) and np.allclose(df.close,prices["SOXS"])
    assert (df.high>=df.close).all()
    sha=hashlib.sha256(df.to_csv(lineterminator="\n").encode()).hexdigest()
    lock=Path("soxs.sha256")
    if lock.exists():
        assert sha==lock.read_text().strip()
    else:
        lock.write_text(sha+"\n")
    df.to_csv(".local/soxs.csv",lineterminator="\n")
    return df

def compare(df,rate):
    c=df.close.to_numpy()
    gap=df.index.to_series().diff().dt.days.values[1:]
    sw=np.lib.stride_tricks.sliding_window_view
    fees=np.cumsum(sw(c[:-1]*gap*rate/365,5),axis=1)
    def loss(v):
        return ((sw(v[1:],5)*1.00036+fees)/c[:-5,None]-1).max(axis=1)
    adverse=loss(df.high.to_numpy())
    event=adverse>=.15
    close=loss(c)>=.15
    soxx=prices["SOXX"].to_numpy()
    proxy=sw(soxx[1:],5).min(axis=1)<=.95*soxx[:-5]
    return dict(apr=rate,n=len(event),events=int(event.sum()),soxx_events=int(proxy.sum()),
                missed=int((event&~proxy).sum()),false=int((~event&proxy).sum()),
                missed_close=int((event&~close).sum()),miss_rate=float((~proxy[event]).mean()),
                phase_miss=[float((~proxy[i::5][event[i::5]]).mean()) for i in range(5)],
                worst=float(adverse.max()),worst_origin=str(df.index[adverse.argmax()].date()),
                p95=float(np.quantile(adverse,.95)))

if __name__=="__main__":
    df=extract(sys.argv[1])
    report=[compare(df,r) for r in [0,.05,.10]]
    print(report)
    Path("r06").mkdir(exist_ok=True)
    Path("r06/labels.json").write_text(json.dumps(report,indent=2)+"\n")

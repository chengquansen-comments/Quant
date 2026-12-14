from stress268 import extend,pd,np,Path,storage,parse
from joint265 import dataset,ridge
from datetime import datetime,timezone
from update import read
import hashlib,zipfile,subprocess,json
lock="18d2cc2645cb8e50904f5f9c8ca0d443c22f0c0b"
def observed(day,root,digests=None):
    returns=[]
    refs={}
    for k in ["BTCUSDT","ETHUSDT"]:
        name=f"{k}-1m-{day}.zip"
        p=root/name
        sha,expected=Path(str(p)+".CHECKSUM").read_text().split()
        assert name==expected and (digests is None or digests[k]==sha)
        t=parse(p,sha)
        with zipfile.ZipFile(p) as z:
            with z.open(z.namelist()[0]) as f:
                a=pd.read_csv(f,usecols=[0,6])
                assert (a.iloc[:,1]-a.iloc[:,0]).eq(59999).all() and len(a)==1440
        assert t.index.equals(pd.date_range(day,periods=1440,freq="min",tz="UTC"))
        assert np.isfinite(t.values).all() and t.gt(0).all(axis=None)
        returns.append(np.diff(np.log(np.r_[t[1].iloc[0],t[4].values[4::5]])))
        refs[k]=sha
    x,y=returns
    v=dict(z=np.arctanh(x@y/np.sqrt((x@x)*(y@y))),q=.5*np.log((x-y)@(x-y)),btc=.5*np.log(x@x),eth=.5*np.log(y@y))
    return v,refs
def compute():
    for name in ["joint264.py","joint265.py","freeze267.md","calendar28.py","stress268.py","freeze272.md"]:
        b=subprocess.check_output(["git","show",lock+":./"+name])
        assert b.replace(b"\r\n",b"\n")==Path(name).read_bytes().replace(b"\r\n",b"\n")
    f,_=extend()
    values,refs=observed("2026-12-13",storage)
    f.loc[pd.Timestamp("2026-12-13")]=values
    rows=[]
    for k in ["z","q"]:
        d,s,c,w=dataset(f,k,1)
        tr=d[d.end<"2026-10-01"]
        old=pd.read_csv(f".local/r267-{k}-lag.csv",index_col=0,parse_dates=[0])
        old=old.loc["2026-10-01":]
        assert len(tr)>=500 and tr.end.max()<pd.Timestamp("2026-10-01")
        te=pd.DataFrame(index=[pd.Timestamp("2026-12-14")])
        for col in ["z","q","btc","eth"]:
            for window in (1,7,30):
                block=f[col].iloc[-window:]
                assert len(block)==window and block.notna().all()
                te[col+str(window)]=block.mean()
        end=pd.Timestamp("2026-12-15")
        te["weekend"]=float(end.dayofweek>=5)
        for i,name in enumerate(w):
            assert name=="dow_"+str(i)
            te[name]=float(end.dayofweek==i)
        row=dict(target=k,observed="2026-12-13",label="2026-12-15",n_train=len(tr),training_through=tr.end.max().date(),
            U=tr.y.mean(),latest=f[k].iloc[-1],priorweek=f.at[end-pd.Timedelta(days=7),k])
        for m,cols in [("S",s),("C",c)]:
            for tag,add in [("",[]),("full",w),("weekend",["weekend"])]:
                assert np.max(abs(ridge(tr,d.loc[old.index],cols+add)-old[m+tag]))<1e-12
                row[m+tag]=ridge(tr,te,cols+add)[0]
        rows.append(row)
    return pd.DataFrame(rows),refs
def issue():
    dst=Path("r272")
    p=dst/"predictions.csv"
    receipt=dst/"receipt.json"
    issued=datetime.now(timezone.utc)
    if not p.exists() and str(issued.date())!="2026-12-14":raise ValueError("closed")
    a,refs=compute()
    assert len(a)==2 and not a.isna().any(axis=None)
    b=a.to_csv(index=False,float_format="%.14g",lineterminator="\n").encode()
    digest=hashlib.sha256(b).hexdigest()
    if p.exists():
        assert p.read_bytes().replace(b"\r\n",b"\n")==b
        assert read(receipt)["sha256_lf"]==digest and read(receipt)["inputs"]==refs
    else:
        now=datetime.now(timezone.utc)
        assert str(now.date())=="2026-12-14" and not receipt.exists()
        dst.mkdir(exist_ok=True)
        with p.open("xb") as f:f.write(b)
        with receipt.open("x",encoding="utf8") as f:
            json.dump(dict(freeze=lock,model="CO-RISK 1.1 lag=1",recorded_utc=now.isoformat(),sha256_lf=digest,
                origins=1,scored=0,status="PENDING_LABELS",inputs=refs),f,indent=2)
            f.write("\n")
    print(a.to_string(index=False))
if __name__=="__main__":issue()

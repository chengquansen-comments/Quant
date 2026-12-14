from minute173 import pd,np,local,Path,lock,write
from calendar28 import prices,ridge
from options61 import load

def data(k):
    a=pd.read_csv(local/(k+".csv"),parse_dates=[0],index_col=0)
    lock(a,"r174/"+k+".json")
    iv,_=load(k[:3])
    annual=(iv/100)**2
    daily=np.exp(2*a.rv)
    assert a.index.equals(pd.date_range(a.index.min(),a.index.max()))
    def realized(n):
        return daily.rolling(n).mean()*365
    f=pd.DataFrame(dict(target=realized(30).shift(-30),lag=realized(30),
        short=np.log(realized(7)),long=np.log(realized(90)),
        ret=np.log(prices[k]).diff(30),iv=annual.shift(freq="D"),same=annual),index=a.index)
    f["end"]=a.index+pd.Timedelta(days=30)
    f["logIV"]=np.log(f.iv)
    f["recent"]=np.log(f.lag)
    f["y"]=np.log(f.target)
    return f
def score(x,p):
    z=x/p
    assert (z>0).all()
    return z-np.log(z)-1

def audit(k,f):
    f=f.dropna(subset=["target","lag","iv","same"])
    rows=[]
    for y,z in [("all",f),*f.groupby(f.index.year)]:
        for name in ["iv","same","lag"]:
            r=z[name]/z.target
            rows.append(dict(asset=k,period=y,input=name,n=len(z),median_ratio=r.median(),over=r.gt(1).sum(),
                QLIKE=score(z.target,z[name]).mean(),mean_difference=(z[name]-z.target).mean()))
    return rows
def predict(f):
    # The contemporaneous label proxy is used only in R220.
    f=f.drop(columns="same").dropna()
    blocks=[]
    for q,g in f.groupby(f.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["target","end","lag","iv"]].copy()
        z["last_train_end"]=tr.end.max()
        z["n_train"]=len(tr)
        z["blend"]=(z.lag+z.iv)*.5
        z["U"]=tr.target.mean()
        for m in ["lag","iv","blend"]:
            z["log_"+m]=np.log(z[m])
        z["log_U"]=tr.y.mean()
        for b,cols in [("S",["recent"]),("C",["recent","short","long","ret"])]:
            for tag,x in [("",cols),("plus",cols+["logIV"])]:
                p=ridge(tr,g,x)
                r=tr.y.values-ridge(tr,tr,x)
                z["log_"+b+tag]=p
                z[b+tag]=np.exp(p)*np.exp(r).mean()
        blocks.append(z)
    return pd.concat(blocks)
def measure(k,z):
    rows=[]
    cols=["lag","iv","blend","U","S","C","Splus","Cplus"]
    separated=[]
    limit=pd.Timestamp.min
    for d,g in z.iterrows():
        if d>=limit:
            separated.append(d)
            limit=g.end
    for field in ("log_MSE","QLIKE"):
        a=pd.DataFrame({m:score(z.target,z[m]) if field=="QLIKE" else
            (np.log(z.target)-z["log_"+m])**2 for m in cols})
        years=a.groupby(a.index.year).sum()
        for b in ["S","C"]:
            x=b+"plus"
            def gain(v):
                return 1-v[x]/v[b]
            omit=gain(years.rsub(a.sum(),axis=1))
            trim=gain(a.rolling("60D").sum().rsub(a.sum(),axis=1))
            rows.append(dict(field=field,asset=k,model=b,n=len(a),first=z.index.min().date(),last=z.index.max().date(),
                separated=len(separated),gain=gain(a.sum()),min_year=omit.min(),omit60=trim.min(),separate_gain=gain(a.loc[separated].sum()),
                **a.mean().to_dict(),**{str(i):v for i,v in gain(years).items()}))
    return rows
if __name__=="__main__":
    for folder in ["r220","r221"]:
        Path(folder).mkdir(exist_ok=True)
    records=[]
    reviews=[]
    for k in ["BTCUSDT","ETHUSDT"]:
        f=data(k)
        records.extend(audit(k,f))
        z=predict(f)
        z.to_csv(".local/r221-"+k+".csv",lineterminator="\n")
        reviews+=measure(k,z)
    a,b=pd.DataFrame(records),pd.DataFrame(reviews)
    write(a,"r220/differences.csv")
    write(b,"r221/scores_by_loss.csv")
    print(a[a.period.eq("all")].to_string(index=False))
    print(b[["field","asset","model","n","separated","gain","min_year","omit60","separate_gain"]].to_string(index=False))

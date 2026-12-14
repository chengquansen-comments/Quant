from spend64 import extract,pd,np,prices,Path,connect,write
from calendar28 import ridge
from signals21 import lock

def panel():
    z,src=extract()
    assert src.input_hash.tolist()==pd.read_csv("r64/coverage.csv").input_hash.tolist()
    d=connect("bars")
    raw=d.sql("""select session,symbol,close from bars where source='alpaca' and market='us_equity'
        and symbol in ('ADI','AMD','AVGO','MU','NVDA','ON','TXN') and adjustment='split'
        and interval='1d' and quality='PASS' order by session,symbol""").df().drop_duplicates()
    raw["day"]=pd.to_datetime(raw.session)
    a=raw.pivot(index="day",columns="symbol",values="close").reindex(prices["SOXX"].index)
    assert (a.dropna()>0).all().all()
    lock(a,"r65/input.json")
    rows=[]
    for k,g in z.groupby("symbol"):
        b=a[k]/prices["SOXX"]
        c=np.log(b)
        f=pd.DataFrame(dict(t=c.diff(63),u=c.diff(21),dd=c-c.rolling(63).max(),v=c.diff().rolling(21).std(),
            end=c.index.to_series().shift(-21),y=c.shift(-21)-c))
        rows.append(g.set_index("origin").join(f))
    f=pd.concat(rows).sort_index(kind="stable")
    return f.dropna().copy()
def walk_event(f):
    d=pd.get_dummies(f.symbol,prefix="firm",dtype=float)
    f=pd.concat([f,d],axis=1)
    parts=[]
    for q,g in f.groupby(f.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<60 or tr.symbol.nunique()<5:
            continue
        assert tr.end.max()<q.start_time
        z=g[["symbol","end","y","x","accession"]].copy()
        z["n_train"]=len(tr)
        z["zero"]=0.
        z["U"]=tr.y.mean()
        for base,cols in [("S",["t"]),("C",["t","u","dd","v"]+list(d.columns))]:
            z[base]=ridge(tr,g,cols)
            z[base+"plus"]=ridge(tr,g,cols+["x"])
        parts.append(z)
    return pd.concat(parts)
if __name__=="__main__":
    Path("r65").mkdir(exist_ok=True)
    f=panel()
    z=walk_event(f)
    print("eligible",len(f),"scored",len(z),"unique days",z.index.nunique(),"max training",z.n_train.max())
    z.to_csv(".local/r65.csv",lineterminator="\n")
    support=z.groupby(["symbol",z.x.gt(0).rename("increase")]).size().reset_index(name="n")
    write(support,"r65/support.csv")
    print(support.groupby("increase").n.sum())
    a=z[["zero","U","C","Cplus","S","Splus"]].sub(z.y,axis=0).pow(2)
    rows=[]
    for b in ("S","C"):
        x=b+"plus"
        def skill(t):
            return 1-t[x]/t[b]
        firms=a.groupby(z.symbol).sum()
        q=a.groupby(a.index.to_period("Q")).sum()
        best=(q[b]-q[x]).nlargest(2).index
        yr=skill(a.groupby(a.index.year).sum())
        row=dict(baseline=b,n=len(a),base_mse=a[b].mean(),candidate_mse=a[x].mean(),zero=a.zero.mean(),mean=a.U.mean(),
                 skill=skill(a.sum()),min_firm=skill(firms.rsub(a.sum(),axis=1)).min(),omit2=skill(q.drop(best).sum()),
                 q1=str(best[0]),q2=str(best[1]),positive_years=int(yr.gt(0).sum()),**{str(i):v for i,v in yr.items()})
        rows.append(row)
    print(pd.DataFrame(rows).to_string(index=False))
    write(pd.DataFrame(rows),"r65/diagnosis.csv")

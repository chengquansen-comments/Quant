from shared113 import common,prices,pd,np,Path,write
from signals21 import frame,rates,lock,fit
from delivery90 import inputs as delivery
from venue95 import panel as venue
from stock111 import inputs as stock

def masks():
    d=delivery()
    fee=rates()
    lock(fee,"r22/input.json")
    g=venue()
    s,_=stock()
    c=prices["BTCUSDT"]/prices["ETHUSDT"]
    prices["BTCETHUSDT"]=c
    df,_=frame("BTCETHUSDT",pd.Series(0.,index=c.index),pd.Series(0.,index=c.index))
    valid=pd.DataFrame(index=c.index)
    valid["r92"]=d.BTCUSDT.notna()&d.ETHUSDT.notna()&fee.notna().all(axis=1)
    valid["r96"]=g[["relative","price"]].notna().all(axis=1)
    valid["r111"]=s.notna().all(axis=1)
    valid["intersection"]=valid.eq(True).all(axis=1)
    valid["own"]=True
    return df.dropna(),valid.eq(True)
def estimate(data,masks,shared):
    tests=shared["r111"]
    rows=[]
    groups=[]
    for name,mask in masks.items():
        parts=[]
        for q,g in tests.groupby(tests.index.to_period("Q")):
            tr=data[mask.reindex(data.index)&(data.end<q.start_time)]
            row=dict(training=name,q=str(q),n=len(tr),test=len(g),eligible=len(tr)>=500,last=tr.end.max().date())
            if row["eligible"]:
                x=data.loc[g.index]
                assert x.y.equals(g.y)
                cols=["t","dd","v","down","ew"]
                p=fit(tr[cols].values,tr.y.values,x[cols].values)
                z=pd.DataFrame(dict(y=x.y,B=p,U=tr.y.mean()),index=g.index)
                if name in shared:
                    prev=shared[name].loc[g.index]
                    assert prev.n_train.eq(len(tr)).all()
                    assert np.allclose(z[["U","B"]],prev[["U","B"]],rtol=0,atol=1e-11)
                parts.append(z)
                row.update(rate=tr.y.mean(),B=p.mean())
            rows.append(row)
        z=pd.concat(parts)
        groups.append((name,z))
    write(pd.DataFrame(rows),"r114/folds.csv")
    return groups
if __name__=="__main__":
    Path("r114").mkdir(exist_ok=True)
    panels=estimate(*masks(),common())
    ix=panels[0][1].index
    for _,z in panels:
        ix=ix.intersection(z.index)
    rows=[]
    for name,z in panels:
        z=z.loc[ix]
        for group,g in [("all",z),*z.groupby(z.index.year),*[("phase"+str(j),z.iloc[j::7]) for j in range(7)]]:
            a=g[["U","B"]].sub(g.y,axis=0).pow(2)
            rows.append(dict(training=name,group=group,n=len(g),U=a.U.mean(),B=a.B.mean(),B_gain=1-a.B.mean()/a.U.mean()))
    out=pd.DataFrame(rows)
    write(out,"r114/comparison.csv")
    print(out[out.group=="all"].to_string(index=False))

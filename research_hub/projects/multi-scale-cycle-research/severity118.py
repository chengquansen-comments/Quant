from morning101 import inputs,B,pd,np,Path,write,ridge,paired
from direct import direct,prices
from opening29 import bars

def severity():
    d=bars()
    fee=(d.close.shift()*d.index.to_series().diff().dt.days*.05/365).fillna(0).cumsum()
    loss=((d.high*1.00036+fee).rolling(5).max().shift(-5)-fee)/d.close-1
    loss=loss.clip(lower=0).dropna()
    y,_=direct()
    assert loss.ge(.15).equals(y.dropna().eq(1))
    return loss
def describe(z):
    rows=[]
    for label,g in [("all",z),*z.groupby(z.index.year),*[("phase"+str(j),z.iloc[j::5]) for j in range(5)]]:
        hit=g>=.15
        rows.append(dict(group=label,n=len(g),hits=int(hit.sum()),mean=g.mean(),p90=g.quantile(.9),p95=g.quantile(.95),
            mean_if_hit=g[hit].mean(),mean_excess=(g-.15).clip(lower=0).mean(),
            share_below=g[~hit].sum()/g.sum(),share_if_hit=g[hit].sum()/g.sum(),
            largest_three=g.nlargest(3).sum()/g.sum()))
    return pd.DataFrame(rows)
def estimate(loss,first="2017",stop="2023"):
    f=inputs()
    f["end"]=f.end_risk
    f["y"]=loss.reindex(prices["SOXS"].index).shift()
    a=f[f.end<stop].dropna(subset=B+["g","end","y"])
    assert a.y.ge(.15).eq(a.risk).all()
    rows=[]
    for q,g in a[a.index>=first].groupby(lambda t:t.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["end","y"]].copy()
        z["U"]=tr.y.mean()
        z["scaled"]=g.ew*(tr.y/tr.ew).mean()
        z["structural"]=(np.exp(g.g)*((1+tr.y)/np.exp(tr.g)).mean()-1).clip(lower=0)
        for b,c in [("gap",["g"]),("S",["down"]),("SG",["down","g"]),("C",B),("CG",B+["g"])]:
            z[b]=np.maximum(ridge(tr,g,c),0)
        rows.append(z)
    return pd.concat(rows)
def metrics(z):
    err=z.drop(columns=["end","y"]).sub(z.y,axis=0)
    a=err.abs()
    years=a.groupby(a.index.year).sum()
    b=err.pow(2)
    ix=prices["SOXS"].index.get_indexer(z.index)
    phase=a.groupby((ix-ix[0])%5).sum()
    rows=[]
    for name in ("S","C"):
        x=name+"G"
        def gain(u):
            return 1-u[x]/u[name]
        annual=gain(years)
        p=paired(a[name],a[x])
        omit=gain(years.rsub(a.sum(),axis=1)).min()
        trim=gain(a.drop(z.y.nlargest(3).index).sum())
        raw=gain(a.sum())
        square=gain(b.sum())
        best=a[["U","scaled","gap","structural"]].mean().min()
        good=min(raw,square)>=.01 and a[x].mean()<best and (annual>0).mean()>.5 and min(trim,omit,p["omit2"])>0
        rows.append(dict(base=name,n=len(z),mae=a[name].mean(),updated_mae=a[x].mean(),skill=raw,
           mse=b[name].mean(),updated_mse=b[x].mean(),mse_gain=square,omit_two=p["omit2"],worst_year_out=omit,
           trim=trim,pass_screen=bool(good),**{str(i):v for i,v in annual.items()},
           **{f"phase{i}":v for i,v in gain(phase).items()}))
    return pd.DataFrame(rows),pd.DataFrame(dict(mae=a.mean(),mse=b.mean())).rename_axis("model").reset_index()
if __name__=="__main__":
    for f in ["r117","r118"]:
        Path(f).mkdir(exist_ok=True)
    l=severity()
    d=describe(l)
    print(d.iloc[0].to_dict())
    write(d,"r117/severity.csv")
    z=estimate(l)
    z.to_csv(".local/r118.csv",lineterminator="\n")
    a,b=metrics(z)
    write(a,"r118/comparison.csv")
    write(b,"r118/controls.csv")
    print(a.iloc[:,:12].to_string(index=False))
    print(b.to_string(index=False))

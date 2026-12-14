from venues58 import fetch,Path,pd,np,write

def score(k,pair,row):
    a,sha=fetch((pair,k))
    assert sha==row.sha
    w=pd.read_csv(".local/r56-"+k+".csv",index_col=0,parse_dates=[0])
    assert (w.index+pd.Timedelta(days=1)).equals(a.index)
    label=np.log(np.log(a.high/a.low)).values
    rows=[]
    for b,x,t in [("C","X","full"),("HAR","Hplus","Hfull")]:
        base,model=(b,x) if k in ("BTCUSDT","ETHUSDT") else (x,t)
        loss=w[[base,model]].sub(label,axis=0).pow(2)
        def skill(g):
            return 1-g[model]/g[base]
        d=loss[base]-loss[model]
        block=d.rolling(7).sum()
        def omit(end):
            return skill(loss[(loss.index>end)|(loss.index<=end-pd.Timedelta(days=7))].sum())
        groups=skill(loss.groupby(w.weekend).sum())
        rows.append(dict(market=pair,asset=k,model=b,n=len(w),mse=loss[model].mean(),base_mse=loss[base].mean(),
            skill=skill(loss.sum()),weekday=groups[0.],weekend=groups[1.],minus_best=omit(block.idxmax()),
            minus_worst=omit(block.idxmin()),worst_target=(d.idxmin()+pd.Timedelta(days=1)).date(),
            max_abs_target=(d.abs().idxmax()+pd.Timedelta(days=1)).date()))
    return rows
if __name__=="__main__":
    Path("r161").mkdir(exist_ok=True)
    rows=[]
    for row in pd.read_csv("r58/venues.csv").itertuples():
        if row.provider!="binance":
            rows.extend(score(row.asset,row.provider,row))
    out=pd.DataFrame(rows)
    write(out,"r161/stress.csv")
    print(out[out.model.eq("C")].to_string(index=False))

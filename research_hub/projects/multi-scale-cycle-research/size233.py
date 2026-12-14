from mix232 import pd,np,prices,Path,write,pair
from signals21 import rates,lock
from screen import panel,fit
def run(asset,q,f,audit=False):
    c=prices[asset]
    ix=c.index
    direction=asset=="BTCETHUSDT"
    a,_=panel(asset,c)
    a=a.drop(columns="x").join(q[["g","h","w","p"]].reindex(ix,method="ffill",tolerance=pd.Timedelta(days=6)))
    a["f"]=f
    a["r"]=np.log(c).diff(7)
    if direction: a["y"]=a.r.shift(-7).gt(0).astype(float).where(c.shift(-7).notna())
    a=a.dropna()
    simple=["r","down","f"]
    complex_=simple+["t","dd","v","ew"]
    specs={"U":[],"T":["t"],"S0":simple,"C0":complex_}
    for name,features in [("S",simple),("C",complex_)]:
        specs[name]=features+["g","h"]
        specs[name+"x"]=specs[name]+["w"]
        if audit:
            specs[name+"p"]=specs[name]+["p"]
            specs[name+"w"]=features+["w"]
    results=[]
    for p,test in a[a.index.dayofweek==4].groupby(lambda t:t.to_period("Q")):
        train=a[a.end<p.start_time]
        if len(train)<500:continue
        z=test[["y","w","end"]].copy()
        z["n_train"]=len(train)
        z["last"]=train.end.max()
        for k,cols in specs.items():
            z[k]=fit(train[cols].to_numpy(),train.y.to_numpy(),test[cols].to_numpy())
        results.append(z)
    z=pd.concat(results)
    assert z.index.is_unique and (z.end.iloc[:-1].values<=z.index.values[1:]).all()
    assert z.w.eq(q.w.reindex(z.index)).all()
    if audit: return z
    z.to_csv(".local/r233-"+asset+".csv",index_label="day")
    loss=(z[list(specs)].sub(z.y,axis=0))**2
    av=loss.mean()
    group=pd.crosstab(np.sign(z.w),z.y).reindex(index=[-1,1],columns=[0,1],fill_value=0)
    enough=len(z)>=100 and z.y.sum()>=30 and group.min().min()>=30
    row=dict(id=asset,asset=asset,n=len(z),events=int(z.y.sum()),first=str(z.index[0].date()),last=str(z.index[-1].date()),
        n0=z.n_train.min(),n1=z.n_train.max(),neg0=group.loc[-1,0],neg1=group.loc[-1,1],pos0=group.loc[1,0],pos1=group.loc[1,1],**av)
    ok=av.Cx<min(av.drop(["Cx","Sx"]).min(),.25 if direction else 1)
    for k in ["S","C"]:
        def skill(l):return 1-l[k+"x"].mean()/l[k].mean()
        annual=loss.groupby(loss.index.year).mean()
        delta=1-annual[k+"x"]/annual[k]
        omit=min(skill(loss[loss.index.year!=y]) for y in annual.index)
        blocks=(z.index-z.index.min()).days//28
        top=(loss[k]-loss[k+"x"]).groupby(blocks).sum().nlargest(2).index
        drop=skill(loss[~blocks.isin(top)])
        row[k+"_skill"]=skill(loss)
        row[k+"_omit"]=omit
        row[k+"_drop"]=drop
        for y,v in delta.items(): row[k+str(y)]=v
        ok=ok and skill(loss)>=.01 and len(delta)>=3 and delta.gt(0).mean()>.5 and min(omit,drop)>0
    row.update(skill=row["C_skill"],pass_screen=bool(ok and enough),outcome="BLOCKED" if not enough else ("EXPLORATORY" if ok else "REJECTED"))
    return row
if __name__=="__main__":
    b,e,q=pair()
    f=rates()
    lock(f,"r22/input.json")
    prices["BTCETHUSDT"]=prices["BTCUSDT"]/prices["ETHUSDT"]
    for n,cases in [(233,[("BTCETHUSDT",q,f.BTCUSDT-f.ETHUSDT)]),(234,[("BTCUSDT",b,f.BTCUSDT),("ETHUSDT",e,f.ETHUSDT)])]:
        Path(f"r{n}").mkdir(exist_ok=True)
        out=pd.DataFrame([run(*args) for args in cases])
        write(out,f"r{n}/scores.csv")
        print(out.T.to_string())

from money191 import vintage,connect,prices,pd,np,ridge,Path,write

def rerun(k,frame):
    r=np.log(prices[k]).diff()
    rms=lambda n: .5*np.log(r.pow(2).rolling(n).mean())
    p=pd.DataFrame(dict(v28=rms(28),v7=rms(7),v91=rms(91),ret=np.log(prices[k]).diff(28),
        y=rms(28).shift(-28),end=r.index.to_series().shift(-28)))
    a=frame.join(p).dropna()
    rows=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<104:
            continue
        z=g[["y","end"]].copy()
        for b,cols in [("S",["v28"]),("C",["v28","v7","v91","ret"])]:
            for name,extra in [("price",[]),("assets",["assets"]),("money",["money"]),("both",["money","assets"]),
                ("INVALID",["final","assets"])]:
                z[b+name]=ridge(tr,g,cols+extra)
        rows.append(z)
    z=pd.concat(rows)
    ref=pd.read_csv(".local/r191-"+k+".csv",parse_dates=[0],index_col=0)
    assert ref.index.equals(z.index)
    for b in ("S","C"):
        assert np.allclose(z[[b+"price",b+"money",b+"both"]],ref[[b+"raw",b,b+"plus"]],rtol=0,atol=1e-11)
    return z

def decompose(k,z,b):
    names=["price","assets","money","both","INVALID"]
    losses=z[[b+s for s in names]].sub(z.y,axis=0).pow(2)
    losses.columns=names
    valid=[]
    invalid=[]
    gain=losses.price-losses.both
    sums=gain.rolling(13).sum().iloc[12:].to_numpy()
    i=int(np.argmax(np.maximum.accumulate(sums[:-13])+sums[13:]))+13
    j=int(np.argmax(sums[:i-12]))
    keep=np.ones(len(z),dtype=bool)
    keep[i:i+13]=keep[j:j+13]=False
    for label,g in [("all",losses),("omit_two",losses[keep]),*losses.groupby(z.index.year)]:
        l=g.mean()
        wa=.5*(l.price-l.assets+l.money-l.both)
        mm=.5*(l.price-l.money+l.assets-l.both)
        assert abs(wa+mm-l.price+l.both)<1e-12
        valid.append(dict(asset=k,model=b,period=label,n=len(g),price=l.price,assets=l.assets,money=l.money,both=l.both,
            overall=1-l.both/l.price,balance_share_of_base=wa/l.price,money_share_of_base=mm/l.price,
            balance_alone=1-l.assets/l.price,balance_after_money=1-l.both/l.money))
        invalid.append(dict(status="INVALID_FINAL_VINTAGE",asset=k,model=b,period=label,n=len(g),correct=l.both,
            invalid=l.INVALID,artificial_gain=1-l.INVALID/l.both))
    return valid,invalid

if __name__=="__main__":
    for folder in ("r192","r193"):
        Path(folder).mkdir(exist_ok=True)
    d=connect("observations")
    w,_,_=vintage("WALCL",d)
    m,_,_=vintage("M2SL",d)
    final,_,_=vintage("M2SL",d,True)
    assert final.index.equals(m.index)
    x=pd.DataFrame(dict(assets=w,money=m.reindex(w.index,method="ffill",tolerance=pd.Timedelta(days=45)),
                        final=final.reindex(w.index,method="ffill",tolerance=pd.Timedelta(days=45)))).dropna()
    real=[]
    fake=[]
    for k in ("BTCUSDT","ETHUSDT"):
        z=rerun(k,x)
        for b in ("S","C"):
            v,f=decompose(k,z,b)
            real+=v
            fake+=f
    for rows,path in [(real,"r192/attribution.csv"),(fake,"r193/invalid.csv")]:
        out=pd.DataFrame(rows)
        write(out,path)
        print(out[out.period=="all"].to_string(index=False))

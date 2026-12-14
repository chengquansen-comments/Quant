from extension137 import inputs,B,prices,panel,daily,pre,write,Path,pd,np

def data():
    main=pd.read_csv(".local/r102.csv",index_col=0,parse_dates=[0])
    later=pd.read_csv(".local/r137.csv",index_col=0,parse_dates=[0]).loc["2026-10-16":]
    archive=pd.concat([main,later])
    h=inputs().dropna(subset=B+["g","risk","end_risk","activity","range_day","x"])
    d,_=daily()
    prices["ext"]=1/d.close
    a=panel("ext",d.close)[0][B].shift()
    a["g"]=np.log(pre()/d.close.shift())
    assert len(archive)==965 and archive.index.is_unique
    return h,a.loc[archive.index],archive

def weights(x,y):
    z=np.c_[np.ones(len(x)),np.clip(x,-5,5)]
    w=np.zeros(z.shape[1])
    l2=np.diag([0]+[10]*x.shape[1])
    for i in range(60):
        p=1/(1+np.exp(-np.clip(z@w,-35,35)))
        step=np.linalg.solve(z.T@(z*(p*(1-p))[:,None])+l2,z.T@(p-y)+l2@w)
        w-=step
        if max(abs(step))<1e-9:
            return w
    raise ArithmeticError("logistic fit")
def calculate():
    h,test,z=data()
    blocks=[]
    for period,g in test.groupby(test.index.to_period("Q")):
        tr=h[h.end_risk<period.start_time]
        for model,cols in [("DG",["down","g"]),("BG",B+["g"])]:
            x=tr[cols]
            a=x.to_numpy()
            t=g[cols]
            center,scale=a.mean(0),a.std(0)
            score=(t.to_numpy()-center)/scale
            w=weights((a-center)/scale,tr.risk.values)
            def predict(u):
                return 1/(1+np.exp(-np.clip(w[0]+u@w[1:],-35,35)))
            base=predict(np.clip(score,-5,5))
            assert np.allclose(base,z.loc[g.index,model],rtol=0,atol=1e-10)
            blocks.append(pd.DataFrame(dict(model=model,y=z.loc[g.index,"y"],base=base,other=predict(score),
                beyond=((t<x.min())|(t>x.max())).any(axis=1),outside=((t<x.quantile(.01))|(t>x.quantile(.99))).any(axis=1),
                clipped=(abs(score)>5).any(axis=1),max_z=abs(score).max(axis=1),g_clip=abs(score[:,-1])>5,
                g_tail=(t.g<x.g.quantile(.01))|(t.g>x.g.quantile(.99))),index=g.index))
    return pd.concat(blocks).sort_index()
if __name__=="__main__":
    for folder in ("r139","r140"):
        Path(folder).mkdir(exist_ok=True)
    z=calculate()
    z.to_csv(".local/r140.csv",lineterminator="\n")
    support=[]
    results=[]
    for model,u in z.groupby("model"):
        for key,g in [("R102",u.loc[:"2026-10-15"]),("R137",u.loc["2026-10-16":])]:
            r=dict(model=model,period=key,n=len(g),max_z=g.max_z.max())
            for field in ("beyond","outside","clipped","g_clip","g_tail"):
                r[field]=g[field].sum()
                r[field+"_events"]=int(g.y[g[field]].sum())
            support.append(r)
            results.append(dict(model=model,period=key,n=len(g),rate=g.y.mean(),mean=g.base.mean(),
                unclipped_mean=g.other.mean(),max_diff=(g.base-g.other).abs().max(),
                brier=(g.y-g.base).pow(2).mean(),unclipped_brier=(g.y-g.other).pow(2).mean()))
    for rows,p in [(support,"r139/support.csv"),(results,"r140/test.csv")]:
        a=pd.DataFrame(rows)
        print(a.to_string(index=False))
        write(a,p)

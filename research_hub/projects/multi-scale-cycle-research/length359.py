from epoch356 import era,frames,Path,write,pd,np
from screen import fit
def lengths(e):
    a=e[e.usable].copy()
    a["simple"]=np.log(14/a.length)
    a["error"]=a.retarget-a.simple
    rows=[]
    for label,g in [("all",a),*a.groupby(a.index.year)]:
        uncertain=(np.log(14/(g.length-1))>=0)&(np.log(14/(g.length+1))<=0)
        outside=(g.retarget>np.log(14/(g.length-1)))|(g.retarget<np.log(14/(g.length+1)))
        rows.append(dict(period=label,n=len(g),long=g.length.gt(14).sum(),same=g.length.eq(14).sum(),short=g.length.lt(14).sum(),
            uncertain=uncertain.sum(),outside=outside.sum(),corr=g.retarget.corr(g.simple),sign_opposite=(g.retarget*g.simple<0).sum(),
            mean_abs=g.error.abs().mean(),max_abs=g.error.abs().max()))
    z=a.loc[a.error.abs().nlargest(2).index,["decision","length","retarget","simple","error"]]
    write(z.reset_index(),"r358/largest.csv")
    b=pd.DataFrame(rows)
    write(b,"r358/years.csv")
    print(b.head(1).to_string(index=False))
def compare(k,f):
    a=f.assign(simple=np.log(14/f.length))
    specs=dict(U=[])
    for tag,v in [("S",["down"]),("C",["t","dd","v","down","ew"])]:
        specs[tag+"0"]=v
        specs[tag]=v+["simple"]
        specs[tag+"x"]=v+["simple","retarget"]
        specs[tag+"only"]=v+["retarget"]
    rows=[]
    for q,g in a.groupby(a.index.to_period("Q")):
        t=a[a.end<q.start_time]
        if len(t)<40 or t.y.nunique()<2:continue
        z=g[["end","y"]].copy()
        z["n_train"]=len(t)
        z["last"]=t.end.max()
        for tag,v in specs.items():z[tag]=fit(t[v].values,t.y.values,g[v].values)
        rows.append(z)
    z=pd.concat(rows)
    z.to_csv(".local/r359-"+k+".csv",index_label="day")
    b=z[list(specs)].sub(z.y,axis=0).pow(2)
    out=dict(asset=k,n=len(z),events=int(z.y.sum()),first=z.index[0].date(),last=z.index[-1].date(),max_train=z.n_train.max(),
        constant=.25 if k=="BTCETHUSDT" else None,**b.mean().to_dict())
    for m in ("S","C"):
        def gain(v):return 1-v[m+"x"].sum()/v[m].sum()
        top=(b[m]-b[m+"x"]).nlargest(2).index
        omit=min(gain(b[b.index.year!=y]) for y in b.index.year.unique())
        out.update({m+"_gain":gain(b),m+"_without_two":gain(b.drop(top)),m+"_omit":omit,m+"_vs_price":1-out[m+"x"]/out[m+"0"]})
    return out
if __name__=="__main__":
    for n in (358,359):Path(f"r{n}").mkdir(exist_ok=True)
    e=era()
    lengths(e)
    b=pd.DataFrame([compare(k,f) for k,f in frames(e)])
    write(b,"r359/diagnosis.csv")
    print(b[["asset","n","events","S_gain","C_gain","C_without_two","C_omit","C_vs_price","Cx","U"]].to_string(index=False))

from paper333 import pd,np,Path,write
if __name__=="__main__":
    Path("r337").mkdir(exist_ok=True)
    v=pd.read_csv(".local/r334.csv")
    a=v[v.status.eq("matched")].copy()
    a["slot"]=a.quarter.str[-1].astype(int)
    a["decade"]=a.quarter.str[:3]+"0s"
    a["clean"]=a.shock-a.groupby("slot").shock.transform(lambda s:s.shift().expanding(min_periods=5).median())
    rows=[]
    for era,x in [("all",a),*a.groupby("decade")]:
        for j,g in x.groupby("slot"):
            z=g.dropna(subset=["clean"])
            t=g.shock.drop(g.shock.abs().nlargest(2).index)
            rows.append(dict(era=era,slot=j,n=len(g),positive=g.shock.gt(0).sum(),mean=g.shock.mean(),
                median=g.shock.median(),drop_two=t.mean(),eligible=len(z),sign_flip=z.shock.mul(z.clean).lt(0).sum()))
    b=pd.DataFrame(rows)
    write(b,"r337/seasonality.csv")
    cols=[]
    for k in ["short","finance","supply","demand","total"]:
        g=a.dropna(subset=["clean",k])
        if len(g)<3:continue
        for key in ("shock","clean"):
            u=g[key]
            drop=g.drop(u.abs().nlargest(2).index)
            cols.append(dict(measure=k,signal=key,n=len(g),first=g.quarter.min(),same=(u*g[k]).gt(0).sum(),
                opposite=(u*g[k]).lt(0).sum(),corr=u.corr(g[k]),without_two=drop[key].corr(drop[k])))
    out=pd.DataFrame(cols)
    write(out,"r337/controls.csv")
    print(b[b.era=="all"].round(4).to_string(index=False))
    print(out.round(3).to_string(index=False))

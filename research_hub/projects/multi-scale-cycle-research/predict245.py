from event244 import pd,np,Path,write,frames,fit,ridge,separate
def predict(k,f):
    specs=dict(U=[],S0=["t","down"],C0=["t","dd","v","down","ew"])
    for b in ("S","C"):
        specs[b]=specs[b+"0"]+["gross","stock","inventory"]
        specs[b+"x"]=specs[b]+["innovation"]
    out=[]
    for q,g in f.groupby(f.index.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<50: continue
        z=g[["end","names","y"]].copy()
        z["n_train"]=len(tr)
        z["last"]=tr.end.max()
        for name,cols in specs.items():
            if not cols:z[name]=tr.y.mean()
            elif k=="industry":z[name]=ridge(tr,g,cols)
            else:z[name]=fit(tr[cols].values,tr.y.values,g[cols].values)
        out.append(z)
    z=pd.concat(out)
    if k=="industry":
        z["zero"]=0.
        specs["zero"]=[]
    return z,list(specs)
def run(k,f):
    z,cols=predict(k,f)
    z.to_csv(f".local/r245-{k}.csv",index_label="day")
    s=separate(z)
    rows=[]
    omit=[]
    for field,power in ([("MSE",2),("MAE",1)] if k=="industry" else [("Brier",2)]):
        a=z[cols].sub(z.y,axis=0).abs().pow(power)
        for m in ("S","C"):
            def gain(v):return 1-v[m+"x"].sum()/v[m].sum()
            drop=(a[m]-a[m+"x"]).nlargest(2).index
            annual={year:gain(a[a.index.year!=year]) for year in set(a.index.year)}
            firms={}
            for name in sorted(set("+".join(z.names).split("+"))):
                g=a[~z.names.str.contains(name)]
                firms[name]=gain(g)
                omit.append(dict(target=k,metric=field,model=m,omitted=name,n=len(g),skill=gain(g)))
            rows.append(dict(target=k,metric=field,model=m,n=len(a),separated=len(s),sep_positive=s.y.gt(0).sum(),
                max_train=z.n_train.max(),first=z.index[0].date(),last=z.index[-1].date(),gain=gain(a),
                min_omit_year=min(annual.values()),min_omit_firm=min(firms.values()),drop_two=gain(a.drop(drop)),
                sep_gain=gain(a.loc[s.index]),**a.mean().to_dict()))
    return rows,omit
if __name__=="__main__":
    Path("r245").mkdir(exist_ok=True)
    rows=[]
    firms=[]
    for k,f in frames():
        r,o=run(k,f)
        rows+=r
        firms+=o
    a=pd.DataFrame(rows)
    write(a,"r245/diagnostic.csv")
    write(pd.DataFrame(firms),"r245/omit.csv")
    print(a.to_string(index=False))

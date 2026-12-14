from basket248 import process,sample,Path,switch,write,pd,np,separate
def custom(a,b,c,cols):
    ref=c[cols].values
    mu=ref.mean(0)
    sd=np.maximum(ref.std(0),1e-10)
    def design(z):
        return np.column_stack([np.ones(len(z)),np.clip((z[cols].values-mu)/sd,-5,5)])
    m=design(a)
    w=np.zeros(m.shape[1])
    reg=10*np.eye(len(w))
    reg[0,0]=0
    sigmoid=lambda u:1/(1+np.exp(-np.clip(u,-35,35)))
    for _ in range(60):
        p=sigmoid(m@w)
        step=np.linalg.solve((m.T*(p*(1-p)))@m+reg,m.T@(p-a.y.values)+reg@w)
        w-=step
        if abs(step).max()<1e-9:break
    else:raise ArithmeticError
    return sigmoid(design(b)@w)
def audit():
    tables=[sample("Z2ALTUSDT",q) for q in process().values()]
    src,alt=[x[x.end<switch] for x in tables]
    extra=alt.loc[alt.index.difference(src.index)]
    reference=pd.read_csv(".local/r250.csv",index_col=0,parse_dates=[0])
    z=src.loc[reference.index]
    models={"S":["down","bin"],"C":["t","dd","v","down","ew","bin"]}
    rows=[]
    features=[]
    answers=[]
    for q,g in z.groupby(z.index.to_period("Q")):
        trains=[t[t.end<q.start_time] for t in (src,alt)]
        for k in ["bin","gap"]:
            for i,t in enumerate(trains):
                mu=t[k].mean()
                sd=t[k].std(ddof=0)
                features.append(dict(quarter=str(q),feature=k,scale=i,n=len(t),sd_bps=sd*1e4,
                    cap_extra=int(((extra[k]-mu).abs()>5*sd).sum()),extra_n=len(extra),extra_separate=len(separate(extra)),
                    extra_hits=int(extra.y.sum()),extra_separate_hits=int(separate(extra).y.sum()),
                    extra_sumsq_share=((extra[k]-alt.loc[t.index.union(extra.index),k].mean())**2).sum()/
                        ((alt.loc[t.index.union(extra.index),k]-alt.loc[t.index.union(extra.index),k].mean())**2).sum()))
        for m,cols in models.items():
            for i,t in enumerate(trains):
                for j,c in enumerate(trains):
                    for name,spec in [(m,cols),(m+"x",cols+["gap"])]:
                        prob=custom(t,g,c,spec)
                        if i==j:
                            ref=reference.loc[g.index,("alt_" if i else "")+name]
                            assert np.max(np.abs(ref-prob))<1e-12
                        rows.append(dict(quarter=str(q),model=name,train=i,scale=j,n=len(g),loss=((prob-g.y)**2).mean()))
    b=pd.DataFrame(rows)
    for key,g in [("all",b),*b.groupby("quarter")]:
        for m in models:
            def score(i,k):
                x=g[(g["train"]==i)&(g.scale==i)&g.model.eq(k)]
                return np.average(x.loss,weights=x.n)
            base=score(1,m)-score(0,m)
            improved=score(0,m+"x")-score(1,m+"x")
            answers.append(dict(quarter=key,model=m,base_worse=base,extension_better=improved,delta=base+improved))
    return b,pd.DataFrame(answers),pd.DataFrame(features)
if __name__=="__main__":
    Path("r251").mkdir(exist_ok=True)
    b,a,d=audit()
    write(b,"r251/grid.csv")
    write(a,"r251/decomposition.csv")
    write(d,"r251/leverage.csv")
    print(a.head(2).to_string(index=False),d.head(4).to_string(index=False),sep="\n")
    print((b.loss*b.n).groupby([b.model,b.train,b.scale]).sum()/790)

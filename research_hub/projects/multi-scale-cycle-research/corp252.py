from opening29 import bars,touch,np,pd,Path,write
def load():
    a=bars()
    ix=a.index
    t=touch(a,.05)
    for n,cols in [(102,["Down","DG","B","BG"]),(126,["S","SG","C","CG","PZ"])]:
        g=pd.read_csv(f".local/r{n}.csv",index_col=0,parse_dates=[0])
        j=ix.get_indexer(g.index)
        assert min(j)>1
        origin=j-(1 if n==102 else 2)
        if n==126:assert (pd.to_datetime(g.origin)==ix[origin]).all()
        assert pd.DatetimeIndex(g.end).equals(ix[origin+5])
        first=t["first"].values[origin]
        assert (g.y==(first>0)).all() and (n==102 or (first!=1).all())
        g["origin_id"]=origin
        g["touch_id"]=np.where(first>0,origin+first,np.nan)
        g["phase"]=origin%5
        for _,x in g.groupby("phase"):assert x.origin_id.diff().dropna().ge(5).all()
        yield n,cols,g
def isotonic(p,y):
    _,inverse,n=np.unique(p,return_inverse=True,return_counts=True)
    totals=np.bincount(inverse,weights=y)
    blocks=[]
    for k,(s,m) in enumerate(zip(totals,n)):
        blocks.append((k,k,s,m))
        while len(blocks)>1 and blocks[-2][2]*blocks[-1][3]>=blocks[-1][2]*blocks[-2][3]:
            _,r,x,w=blocks.pop()
            l,_,v,z=blocks.pop()
            blocks.append((l,r,v+x,z+w))
    rates=np.empty(len(n))
    for l,r,s,m in blocks:rates[l:r+1]=s/m
    return rates[inverse],len(blocks)
def profile(g,k):
    p=g[k].to_numpy()
    y=g.y.to_numpy()
    q,num=isotonic(p,y)
    orig=np.mean((p-y)**2)
    best=np.mean((q-y)**2)
    unc=y.mean()*(1-y.mean())
    bias=y.mean()-p.mean()
    assert min(orig-best-bias*bias,unc-best)>=-1e-12
    return dict(model=k,n=len(g),events=int(y.sum()),p=p.mean(),rate=y.mean(),bias=bias,Brier=orig,
        MCB=orig-best,DSC=unc-best,UNC=unc,net=unc-orig,bias_sq=bias**2,pools=num)
def slices(g):
    for yr,a in [("all",g),*g.groupby(g.index.year)]:
        for ph,x in [("all",a),*a.groupby("phase")]:
            yield yr,ph,x
if __name__=="__main__":
    Path("r252").mkdir(exist_ok=True)
    rows=[]
    for n,keys,g in load():
        for yr,ph,a in slices(g):
            for k in keys:rows.append(dict(ref=n,year=yr,phase=ph,**profile(a,k)))
    b=pd.DataFrame(rows)
    write(b,"r252/score.csv")
    print(b[(b.phase=="all")&(b.year.isin(["all",2026]))][["year","model","n","bias","Brier","MCB","DSC","UNC","net","pools"]].to_string(index=False))

from minute173 import monthly,local,lock,write,np,pd,Path
def grid(k):
    x=pd.read_csv(local/(k+".csv"),index_col=0,parse_dates=[0])
    lock(x,"r174/"+k+".json")
    data=[]
    for r in pd.read_csv("r173/pages.csv").itertuples():
        if r.symbol!=k:continue
        m,digest=monthly(k,r.month)
        assert digest==r.sha
        data.append(m)
    a=pd.concat(data).reindex(pd.date_range(x.index[0],periods=len(x)*1440,freq="min"))
    op=a[1].values.reshape(-1,1440)
    cl=a[4].values.reshape(-1,1440)
    ok=x.rv.notna().values
    assert np.isfinite(op[ok]).all() and np.isfinite(cl[ok]).all() and min(cl[ok].min(),op[ok].min())>0
    v=np.diff(np.log(np.column_stack([op[:,0],cl[:,4::5]])),axis=1)
    v[~ok]=np.nan
    assert np.allclose(.5*np.log((v[ok]**2).sum(axis=1)),x.rv.dropna(),atol=1e-12,rtol=0)
    return x.index,v
def compute():
    ix,x=grid("BTCUSDT")
    j,y=grid("ETHUSDT")
    assert ix.equals(j)
    ok=np.isfinite(x+y).all(axis=1)
    x,y=x[ok],y[ok]
    dot=lambda a,b:(a*b).sum(axis=1)
    def cosine(a,b):return dot(a,b)/np.sqrt(dot(a,a)*dot(b,b))
    corr=cosine(x,y)
    assert np.abs(corr).max()<1
    both=dot(x-y,x-y)
    assert np.allclose(both,dot(x,x)+dot(y,y)-2*dot(x,y),rtol=1e-11,atol=1e-18)
    centered=lambda a:a-a.mean(axis=1,keepdims=True)
    coarse=lambda a:a.reshape(len(a),96,3).sum(axis=2)
    remove=np.abs(x*y).argmax(axis=1)
    mask=np.ones_like(x)
    mask[np.arange(len(x)),remove]=0
    r=pd.DataFrame(dict(rho=corr,z=np.arctanh(corr),q=.5*np.log(both),btc=.5*np.log(dot(x,x)),eth=.5*np.log(dot(y,y)),
        center=cosine(centered(x),centered(y)),coarse=cosine(coarse(x),coarse(y)),trimmed=cosine(mask*x,mask*y)),index=ix[ok])
    return r.reindex(ix)
def frozen():
    a=pd.read_csv(".local/r264.csv",parse_dates=[0],index_col=0)
    lock(a,"r264/input.json")
    return a
if __name__=="__main__":
    Path("r264").mkdir(exist_ok=True)
    compute().to_csv(".local/r264.csv",index_label="day")
    f=frozen()
    rows=[]
    for year,g in [("all",f),*f.groupby(f.index.year)]:
        for weekend,a in g.groupby(g.index.dayofweek>=5):
            z=a.dropna()
            v=dict(year=year,weekend=weekend,n=len(z),missing=len(a)-len(z),median=z.rho.median(),
                negative=z.rho.lt(0).sum(),relative_pct=np.exp(z.q.median())*100,mean_z=z.z.mean())
            for k in ["center","coarse","trimmed"]:
                diff=(z[k]-z.rho).abs()
                v[k+"_mean"]=diff.mean()
                v[k+"_max"]=diff.max()
                v[k+"_date"]=diff.idxmax().date()
            rows.append(v)
    b=pd.DataFrame(rows)
    write(b,"r264/measurement.csv")
    print(b.head(2).to_string(index=False))

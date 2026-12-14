from filing238 import data,Path,pd,write
from morning101 import B,fit,np
from update import put
def forecast(f):
    s=["down","g"]
    c=B+["g","abs_g","g2"]
    days=pd.get_dummies(f.index.dayofweek,prefix="d",dtype=float)
    days.index=f.index
    a=f.join(days).assign(y=f.risk,end=f.end_risk).dropna(subset=c+["y","end","event"])
    specs={"gap":["g"],"raw_S":s,"raw_C":c}
    for k,x in [("S",s),("C",c)]:
        specs[k]=x+list(days.columns)
        specs[k+"plus"]=specs[k]+["event"]
    out=[]
    for q,test in a.groupby(a.index.to_period("Q")):
        train=a[a.end<q.start_time]
        g=test[test.event==1]
        if q.year<2023 or len(train)<500 or g.empty:continue
        z=g[["y","end"]].copy()
        z["U"]=train.y.mean()
        z["UE"]=train.y[train.event==1].mean()
        for k,cols in specs.items():z[k]=fit(train[cols].values,train.y.values,g[cols].values)
        out.append(z)
    return pd.concat(out)
def block(d,l):
    n=len(d)
    i=np.random.default_rng(20261214).integers(0,n,size=(19999,(n+l-1)//l))
    ix=(i[:,:,None]+np.arange(l))%n
    avg=(d-d.mean())[ix.reshape(len(i),-1)[:,:n]].mean(1)
    p=(1+(avg>=d.mean()).sum())/20000
    return dict(raw=p,adjusted=min(1,8*p))
def summary(z):
    loss=z.drop(columns=["y","end"]).sub(z.y,axis=0).pow(2)
    sep=[]
    last=pd.Timestamp.min
    for i,r in z.iterrows():
        if i>last:
            sep.append(i)
            last=r.end
    hits=int(z.loc[sep].y.sum())
    scores=loss.mean()
    good=scores.Cplus<scores.drop(["Splus","Cplus"]).min()
    tests={}
    for k in ["S","C"]:
        d=(loss[k]-loss[k+"plus"]).to_numpy()
        def skill(a):return 1-a[k+"plus"].sum()/a[k].sum()
        by={str(y):skill(g) for y,g in loss.groupby(loss.index.year)}
        trim=skill(loss.drop(loss.index[np.argsort(d)[-2:]]))
        value=np.convolve(d,np.ones(10),"valid")
        i,j=max(((a,b) for a in range(len(value)) for b in range(a+10,len(value))),key=lambda x:value[x[0]]+value[x[1]])
        a=value.argmax()
        b=max([u for u in range(len(value)) if abs(u-a)>=10],key=lambda u:value[u])
        def omit(i,j):return skill(loss.drop(loss.index[np.r_[i:i+10,j:j+10]]))
        for l in [5,15]:
            r=block(d,l)
            tests[k+"_"+str(l)]=dict(skill=skill(loss),annual=by,trim=trim,omit=omit(i,j),greedy=omit(a,b),**r)
            good=good and skill(loss)>=.01 and min(*by.values(),trim,omit(i,j))>0 and r["adjusted"]<=.05
    status="BLOCKED" if len(sep)<100 or hits<30 else ("HISTORICAL_ONLY" if good else "REJECTED")
    return dict(freeze="c9fabb1f277a076f7600eb755d2fe5273c435f10",n=len(z),events=int(z.y.sum()),separated=len(sep),
        separated_events=hits,tests=tests,loss=scores.to_dict(),status=status)
if __name__=="__main__":
    Path("r240").mkdir(exist_ok=True)
    t,f=data()
    z=forecast(f)
    z.to_csv(".local/r240.csv",index_label="day")
    s=summary(z)
    put("r240/results.json",s)
    print(s)

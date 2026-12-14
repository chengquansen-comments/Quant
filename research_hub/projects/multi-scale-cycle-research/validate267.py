from joint265 import predict,frozen,np,pd,Path,write
from update import put
from validate250 import block
def check(k,z,v,tag):
    names=["U","latest","priorweek","S","C","Sfull","Cfull","Sweekend","Cweekend"]
    def loss(t):
        return t[names].sub(t.y,axis=0).abs()
    mae=loss(z)
    a=mae**2
    lag=loss(v)**2
    tests={}
    fails=[]
    p=a.mean()
    if p["C"+tag]>=p[names[:5]].min():fails.append("baseline")
    for m in ("S","C"):
        x=m+tag
        def gain(h):return 1-h[x].sum()/h[m].sum()
        annual={str(y):gain(h) for y,h in a.groupby(a.index.year)}
        yearly=min(gain(a[a.index.year!=int(y)]) for y in annual)
        delta=a[m]-a[x]
        trim=gain(a.drop(delta.nlargest(3).index))
        sums=np.convolve(delta,np.ones(28),"valid")
        i=np.argmax(np.maximum.accumulate(sums[:-28])+sums[28:])+28
        j=np.argmax(sums[:i-27])
        drop=gain(a.drop(a.index[np.r_[i:i+28,j:j+28]]))
        if gain(a)<.01:fails.append(m+"-MSE")
        for name,num in {"MAE":gain(mae),"year":min(annual.values()),"omit":yearly,"blocks":drop,"trim":trim,"lag":gain(lag)}.items():
            if num<=0:fails.append(m+"-"+name)
        for l in [28,84]:
            raw=block(delta.values,l)["raw"]
            adj=min(1.,16*raw)
            if adj>.05:fails.append(m+"-p"+str(l))
            tests[m+"_"+str(l)]=dict(skill=gain(a),adjusted=adj,raw=raw,lag_skill=gain(lag),annual=annual,omit=yearly,
                trim=trim,drop=drop,mae=gain(mae),full_over_weekend=1-p[m+"full"]/p[m+"weekend"])
    we=int(z.end.dt.dayofweek.ge(5).sum())
    status="BLOCKED" if len(z)<800 or min(we,len(z)-we)<150 else "REJECTED" if fails else "HISTORICAL_LIMITED"
    return dict(freeze="375068a419a61402fb3317a4308cfea59791655c",n=len(z),lag_n=len(v),weekend=we,loss=p.to_dict(),
        first=str(z.index[0].date()),last=str(z.index[-1].date()),tests=tests,status=status,failures=fails)
if __name__=="__main__":
    Path("r267").mkdir(exist_ok=True)
    data=frozen()
    out={}
    for k in ("z","q"):
        z,v=[predict(data,k,i,"2024","2027") for i in [0,1]]
        for name,d in [("",z),("-lag",v)]:
            d.to_csv(f".local/r267-{k}{name}.csv",index_label="day")
        for tag in ["full","weekend"]:
            row=check(k,z,v,tag)
            out[k+"-"+tag]=row
            print(k,tag,row["n"],row["lag_n"],row["weekend"],row["status"],row["failures"])
            print({name:tuple(round(x[stat],6) for stat in ("skill","lag_skill","adjusted")) for name,x in row["tests"].items()})
    put("r267/results.json",out)

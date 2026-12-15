from timing381 import collect,predict,clocks,pd,np,Path,fit,B,write
from validate250 import block
from update import put
def tests(z,early,late):
    out={}
    fail=[]
    for k in ["S","C"]:
        x=z[k+early]
        y=z[k+late]
        a=(x-z.y).pow(2)
        b=(y-z.y).pow(2)
        def gain(mask):return 1-b[mask].sum()/a[mask].sum()
        skill=1-b.mean()/a.mean()
        years={str(j):gain(z.index.year==j) for j in z.index.year.unique()}
        omit=min(gain(z.index.year!=int(j)) for j in years)
        d=a-b
        w=np.convolve(d,np.ones(28),"valid")
        i=np.argmax(np.maximum.accumulate(w[:-28])+w[28:])+28
        j=np.argmax(w[:i-27])
        keep=np.ones(len(w)+27,dtype=bool)
        keep[i:i+28]=keep[j:j+28]=False
        trim=gain(keep)
        noopen=gain(~z.open_hit)
        if min(omit,trim,noopen,*years.values())<=0:fail.append(k+"-robust")
        if skill<.01:fail.append(k+"-gain")
        if "gap" in z and b.mean()>=z[["gap","U"]].sub(z.y,axis=0).pow(2).mean().min():fail.append(k+"-control")
        for l in [28,84]:
            p=block(d.values,l)["raw"]
            adj=min(1.,12*p)
            if adj>.05:fail.append(k+"-"+str(l))
            out[k+"_"+str(l)]=dict(skill=skill,adjusted=adj,raw=p,annual=years,drop=trim,omit=omit,noopen=noopen,base=a.mean(),after=b.mean())
    return out,fail
def full(f):
    z=predict(f,["0820"]).rename(columns={"S0820":"Sx","C0820":"Cx","Sprior":"S","Cprior":"C"})
    for q,g in z.groupby(z.index.to_period("Q")):
        tr=f[f.end<q.start_time].dropna(subset=["0820"])
        assert len(tr)==g.n_train.iloc[0]
        z.loc[g.index,"U"]=tr.y.mean()
        z.loc[g.index,"gap"]=fit(tr[["0820"]].values,tr.y.values,f.loc[g.index,["0820"]].values)
    return z
if __name__=="__main__":
    Path("r382").mkdir(exist_ok=True)
    f=collect()
    z=full(f)
    z.to_csv(".local/r382.csv",index_label="day")
    t,fail=tests(z,"","x")
    joint=predict(f,list(clocks))
    joint.to_csv(".local/r382-common.csv",index_label="day")
    u,fail2=tests(joint,"0820","0850")
    stop=pd.Timestamp.min
    sep=[]
    for i,r in z.iterrows():
        if i>stop:
            sep.append(r.y)
            stop=r.end
    status="BLOCKED" if len(sep)<100 or sum(sep)<30 else ("REJECTED" if fail else "HISTORICAL_UPDATE_ONLY")
    result=dict(freeze="887f3453ff5a6aec41dbb5b0f842791692d2ea2b",n=len(z),events=int(z.y.sum()),
        first=str(z.index[0].date()),last=str(z.index[-1].date()),separated=len(sep),separated_events=int(sum(sep)),
        loss=z[["U","gap","S","C","Sx","Cx"]].sub(z.y,axis=0).pow(2).mean().to_dict(),
        tests=t,common=u,failures=fail,common_failures=fail2,status=status)
    put("r382/results.json",result)
    print(status,len(z),len(sep),sum(sep),fail,fail2,result["loss"])
    for k,v in t.items():print(k,v["skill"],v["adjusted"],v["annual"],v["drop"])
    print({k:v["adjusted"] for k,v in u.items()})

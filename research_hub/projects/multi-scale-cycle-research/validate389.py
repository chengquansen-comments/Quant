from barrier388 import sample,probs,np,pd,Path,erfc,write
from validate250 import block
from update import put
def assess(a,b,label,L):
    delta=a-b
    v=np.convolve(delta,np.ones(L),"valid")
    i=np.argmax(np.maximum.accumulate(v[:-L])+v[L:])+L
    j=np.argmax(v[:i-L+1])
    keep=np.ones(len(delta),dtype=bool)
    keep[np.r_[i:i+L,j:j+L]]=False
    out={}
    for k in [L,84]:
        p=block(delta.values,k)["raw"]
        out[label+"_"+str(k)]=dict(skill=1-b.mean()/a.mean(),adjusted=min(1.,10*p),raw=p,
            drop=1-b[keep].sum()/a[keep].sum(),starts=[str(a.index[t].date()) for t in [j,i]])
    return out
if __name__=="__main__":
    Path("r389").mkdir(exist_ok=True)
    z=sample()
    dist=np.log((1.15-.05*7/365)/1.00036)
    tests={}
    details={}
    rows=[]
    scale=z.dropna(subset=["future"])
    loss=np.log(scale[["realized","sector","tech"]].div(scale.future,axis=0))
    tests.update(assess(loss.realized**2,loss.sector**2,"scale",42))
    details["scale"]=dict(MSE=loss.pow(2).mean().to_dict(),MAE=loss.abs().mean().to_dict())
    for j in range(21):
        d=loss.iloc[j::21]
        rows.append(dict(phase=j,n=len(d),MSE=1-d.sector.pow(2).sum()/d.realized.pow(2).sum(),
            MAE=1-d.sector.abs().sum()/d.realized.abs().sum()))
    for tag,models in [("close",["Down","B"]),("morning",["DG","BG"])]:
        barrier=np.maximum(0,dist-(z.g if tag=="morning" else z.g*0))
        p={k:(barrier/z[k]/np.sqrt(10/252)).map(erfc) for k in ["sector","tech","realized"]}
        z[tag+"_p"]=p["sector"]
        for m in models:
            base=(z[m]-z.y)**2
            a={k:(z[m]+v)/2 for k,v in p.items()}
            scores={k:(v-z.y)**2 for k,v in a.items()}
            tests.update(assess(base,scores["sector"],m,28))
            details[m]=dict(base=base.mean(),loss={k:v.mean() for k,v in scores.items()},
                abs_bias=abs(z[m].mean()-z.y.mean()),blend_abs_bias=abs(a["sector"].mean()-z.y.mean()))
    z.to_csv(".local/r389.csv",index_label="day")
    assert len(z)<500 and len(scale)<500
    write(pd.DataFrame(rows),"r389/phases.csv")
    put("r389/results.json",dict(freeze="a9db1313ba4fc8f49a6d3a680a9871f960ef4abd",n=len(z),scale_n=len(scale),
        events=int(z.y.sum()),status="BLOCKED",tests=tests,details=details))
    for k,v in tests.items():print(k,round(v["skill"],4),round(v["adjusted"],5),round(v["drop"],5))
    print(pd.DataFrame(rows).describe().round(4))

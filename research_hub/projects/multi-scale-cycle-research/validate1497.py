"""ECB-BLS-NEXT 1.1. Pairing on publication quarter with explicit hold-plus-bias comparator."""
from turn422 import pd,np,out
from update import put
from math import ceil
models=["Sx","Cx"]
controls=["hold","forecast","median","U","zero","adjusted","blend"]
inputs=["period","supplyB3","demandB3","supplyF3","demandF3"]
columns=["origin","mature","last","n_train","y"]+controls+["S","C"]+models
def boot(d,b):
    rng=np.random.default_rng(20261216);hits=0;n=len(d)
    for t in range(0,99999,4096):
        block=rng.integers(0,n,size=(min(4096,99999-t),ceil(n/b)))
        ix=(block[:,:,None]+np.arange(b))%n
        hits+=int((d[ix.reshape(len(block),-1)[:,:n]].mean(axis=1)>=2*d.mean()).sum())
    return (1+hits)/100000
def run():
    data=pd.read_csv("r1489/panel.csv")
    out(data[inputs],"r1497/main_inputs.csv")
    a=pd.read_csv("r1493/paths.csv").query("axis=='demand'").sort_values("origin").copy()
    a["blend"]=(a.hold+a.adjusted)*.5
    assert a.origin.is_unique and (a["last"]<a.origin).all()
    out(a[columns],"r1497/main.csv")
    main=pd.read_csv("r1495/scores.csv").query("asset=='demand'").iloc[0]
    assert main.pass_screen
    seq=pd.PeriodIndex(a.origin,freq="Q").asi8
    g=pd.PeriodIndex(a.mature,freq="Q").year
    y=pd.PeriodIndex(a.origin,freq="Q").year
    i,j=np.where(seq[:,None]+1<seq[None,:])
    diagnostics=[];tests=[];wins=0
    for model in models:
        for ref in [model[0]]+controls:
            for p in [1,2]:
                errors=(a[ref]-a.y).abs().pow(p).to_numpy()
                delta=errors-(a[model]-a.y).abs().pow(p).to_numpy()
                top=np.argmax(delta[i]+delta[j])
                def compare(mask):
                    den=errors[mask].sum()
                    return delta[mask].sum()/den if den else np.nan
                stats=dict(gain=compare(seq>0),trim=compare(~np.isin(np.arange(len(a)),[i[top],j[top]])),
                      recent=compare(y>=2015),clean=compare((y>2021)|(g<2020)),
                      four=min(compare((seq<u)|(seq>=u+4)) for u in seq))
                good=all(t>0 for t in stats.values())
                wins+=int(good)
                diagnostics.append(dict(model=model,ref=ref,loss=p,**stats,base=errors.mean(),with_forecast=errors.mean()-delta.mean(),ok=good))
                if p==2:
                    for b in [4,8]:
                        val=boot(delta,b)
                        tests.append(dict(model=model,ref=ref,block=b,n=len(a),p=val,adjusted=min(1,64*val)))
    d=pd.DataFrame(tests)
    out(d,"r1497/tests.csv")
    out(pd.DataFrame(diagnostics),"r1497/stability.csv")
    count=int(d.adjusted.le(.05).sum())
    info=dict(n=len(a),n_source=len(data),skill=float(main.skill),tests=len(d),passed=count,robust=wins,
          status="HISTORICAL_LIMITED" if count==32 and wins==32 else "REJECTED")
    put("r1497/results.json",info)
    print(info)
def match():
    result={}
    for f,key,keys,values in [("_inputs","inputs",["period"],inputs[1:]),("","forecasts",["origin"],columns[3:]),
                         ("_tests","tests",["model","ref","block"],["n","p"])]:
        def load(file):return pd.read_csv("r1497/tests.csv" if file=="main" and f=="_tests" else "r1497/"+file+f+".csv").set_index(keys).sort_index()
        a=load("main");b=load("independent")
        assert a.index.equals(b.index) and a.index.is_unique
        if not f:assert a[["mature","last"]].eq(b[["mature","last"]]).all().all()
        gap=(a[values]-b[values]).abs()
        if (gap>1e-7).any().any():print(gap[gap.max(axis=1)>1e-7].head(10))
        assert gap.lt(1e-7).all().all(),gap.max()
        result[key]=dict(n=len(a),diff=gap.max().to_dict())
    put("r1497/pairs.json",result)
if __name__=="__main__":run();match()

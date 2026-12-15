"""US-CLOCK v1.0. All time indexes are availability quarters unless marked economic."""
from pathlib import Path
import hashlib,json,subprocess
import pandas as pd
import numpy as np
from itertools import permutations
base="c1db239e6c3bb40a331116201d6c4d88d762157f"
keys=["g","p","policy","supply"]
def out(f,name):
    p=Path(name)
    p.parent.mkdir(exist_ok=True)
    f.to_csv(p,index=False,float_format="%.12g",lineterminator="\n")
def table(file):
    raw=subprocess.check_output(["git","show",base+":./"+file])
    assert raw.replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
    x=pd.read_csv(file,index_col=0)
    x.index=pd.PeriodIndex(x.index,freq="Q")
    assert x.index.equals(pd.period_range(x.index.min(),x.index.max(),freq="Q"))
    return x
def frames():
    old=table("r414/quarterly.csv")
    survey=table("r411/clocks.csv")
    v=old.loc[:"2026Q3",["g","p","g_recent","p_recent","g_prior","p_prior"]]
    assert len(v)==244 and len(survey)==66 and v.g.count()==241
    a=survey.join(v)
    econ=a[keys].copy()
    econ[["g","p","supply"]]=econ[["g","p","supply"]].shift(-1)
    return a,v,econ
def direction(x):
    return np.sign(x).replace(0,np.nan).groupby(x.isna().cumsum()).ffill().where(x.notna())
def support(f,labels):
    rows=[]
    for k in labels:
        x=f[k];d=direction(x)
        for z in [-1,0,1]:
            mask=np.sign(x)==z
            flip=(d*d.shift()<0)&mask
            rows.append(dict(axis=k,sign=z,n=mask.sum(),years=x[mask].index.year.nunique(),
                runs=(mask&~mask.shift(fill_value=False)).sum(),changes=flip.sum(),
                confirmed=(flip&d.eq(d.shift(-1))).sum(),dates=" ".join(map(str,f.index[flip]))))
    return pd.DataFrame(rows)
def corr(a,h):
    f=a.rank().to_numpy(copy=True)
    f-=f.mean(axis=0)
    if h:
        y=f[:,2:]
        f=f[:,:2]-y@np.linalg.lstsq(y,f[:,:2],rcond=None)[0]
    x,y=f[:,0],f[:,1]
    return (x@y)/np.sqrt((x@x)*(y@y)) if x@x and y@y else np.nan
def leads(f,labels=keys):
    rows=[]
    for x,y in permutations(labels,2):
        for h in [0,1,2,4]:
            a=f[[x,y]]
            keep=a.notna().all(axis=1).rolling(h+1).sum().shift(-h).eq(h+1)
            z=pd.DataFrame({"x":a[x],"future":a[y].shift(-h),"current":a[y]})[keep]
            n=len(z)
            # Remove whole windows intersecting excluded dates, not only origins.
            def subset(first,last):
                return z[((z.index+h).year<first)|(z.index.year>last)]
            loo=[corr(subset(yr,yr),h) for yr in range(f.index.year.min(),f.index.year.max()+1)]
            rows.append(dict(source=x,target=y,h=h,n=n,rank=corr(z,0),partial=corr(z,h) if h else None,
                 min_omit=min(loo),max_omit=max(loo),ex_shock=corr(subset(2020,2021),h),
                 disjoint=len(z.iloc[::h+1])))
    return pd.DataFrame(rows)
def reversal(s,h):
    d=direction(s)
    shifts=pd.concat([d.shift(-i) for i in range(h+2)],axis=1)
    t=shifts.iloc[:,:h].eq(d,axis=0).all(axis=1)&shifts.iloc[:,h:].eq(-d,axis=0).all(axis=1)
    return t.astype(float).where(shifts.notna().all(axis=1))
def ridge(x,y,test):
    mu=x.mean(axis=0)
    sd=x.std(axis=0)
    sd[sd<1e-12]=1
    z=(x-mu)/sd
    b=np.linalg.solve(z.T@z+4*np.eye(x.shape[1]),z.T@(y-y.mean()))
    return y.mean()+(test-mu)/sd@b
def rolling(a,s,c,add,minimum=20,binary=True):
    a=a.dropna(subset=list(set(s+c+add+["y","mature"]))).copy()
    rows=[]
    for i,q in enumerate(a.index):
        tr=a[a.mature<q]
        if len(tr)<minimum:continue
        y=tr.y.to_numpy(float)
        if binary and min(y.sum(),len(y)-y.sum())<3:continue
        r=dict(origin=q,mature=a.mature.iloc[i],last=tr.mature.max(),n_train=len(y),y=a.y.iloc[i],U=y.mean())
        for name,cols in [("S",s),("C",c),("Sx",s+add),("Cx",c+add)]:
            v=ridge(tr[cols].to_numpy(float),y,a[cols].iloc[i].to_numpy(float))
            r[name]=np.clip(v,.01,.99) if binary else v
        rows.append(r)
    return pd.DataFrame(rows)
def metrics(z,power=2):
    if z.empty:return {}
    a=z[["S","C","U","Sx","Cx"]].sub(z.y,axis=0).abs().pow(power)
    r=dict(first=str(z.origin.min()),final=str(z.origin.max()),years=z.origin.dt.year.nunique(),**a.mean().to_dict())
    for b in ["S","C"]:
        def gain(v):
            return 1-v[b+"x"].sum()/v[b].sum() if v[b].sum()>0 else np.nan
        v=(a[b]-a[b+"x"])
        def exc(y1,y2):return a[(z.mature.dt.year<y1)|(z.origin.dt.year>y2)]
        r.update({b+"_gain":gain(a),b+"_trim":gain(a.drop(v.nlargest(2).index)),
            b+"_year":min(gain(exc(y,y)) for y in range(z.origin.min().year,z.mature.max().year+1)),
            b+"_ex":gain(exc(2020,2021))})
    return r
def valid(r):
    return all(r[b+k]>0 for b in ["C","S"] for k in ["_gain","_trim","_year","_ex"]) and max(r["Cx"],r["Sx"])<r["U"]
def experiment(f,labels,mode):
    scores=[];events=[];pred=[]
    for k in labels:
        for h in [1,2]:
            v=f.copy()
            v["direction"]=direction(v[k])
            v["lag"]=v[k].shift()
            v["zero"]=v[k].eq(0).astype(float)
            v["mature"]=v.index+h+1
            v["y"]=reversal(v[k],h)
            s=[k,"direction","zero"]
            c=s+["lag"]+(["short","demand"] if mode=="survey" else [k+"_recent",k+"_prior"])
            add=[p for p in labels if p!=k]
            t=v.dropna(subset=c+add+["y"])
            events.append(dict(axis=k,h=h,n=len(t),positive=t.y.sum(),negative=len(t)-t.y.sum(),
                               into_positive=((t.y==1)&(t.direction<0)).sum(),starts=" ".join(map(str,t.index[t.y==1]+h))))
            z=rolling(t,s,c,add)
            if len(z):pred.append(z.assign(axis=k,h=h))
            r=metrics(z)
            hits=int(z.y.sum()) if len(z) else 0
            supported=min(hits,len(z)-hits)>=10
            passed=bool(supported and valid(r))
            scores.append(dict(id=k+"-"+str(h),asset="US_"+k,n=len(z),positive=hits,
                      skill=r.get("C_gain",0),pass_screen=passed,outcome="EXPLORATORY" if passed else "REJECTED" if supported else "BLOCKED",
                      **r))
    return pd.DataFrame(scores),pd.DataFrame(events),pd.concat(pred,ignore_index=True)
if __name__=="__main__":
    a,v,econ=frames()
    out(support(a,keys+["short","demand"]),"r418/support.csv")
    out(support(v,["g","p"]),"r418/long.csv")
    for clock,f in [("release",a),("economic",econ)]:out(leads(f),"r419/"+clock+".csv")
    out(leads(v,["g","p"]),"r419/long.csv")
    for i,f,labels,mode in [(421,a,keys,"survey"),(422,v,["g","p"],"long")]:
        scores,events,pred=experiment(f,labels,mode)
        out(events,"r420/"+mode+".csv")
        out(scores,f"r{i}/scores.csv")
        out(pred,f"r{i}/predictions.csv")
        print(scores[["id","n","positive","S_gain","C_gain","C_trim","C_ex","outcome"]].round(4).to_string(index=False))

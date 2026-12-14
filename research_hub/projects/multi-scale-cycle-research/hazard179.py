from morning101 import inputs,pd,np,Path,write,fit,B,paired
from opening29 import touch,bars

def events():
    d=bars()
    first=touch(d,.05)
    f=inputs().dropna(subset=B+["g","risk","end_risk","range_day","x","activity"]).copy()
    f["first"]=first["first"].reindex(d.index).shift()
    assert f["first"].gt(0).eq(f.risk).all()
    f["end"]=f.end_risk
    return f

def pava(v):
    blocks=[]
    for x in v:
        blocks.append([x,1])
        while len(blocks)>1 and blocks[-2][0]>blocks[-1][0]:
            v2,n2=blocks.pop()
            v1,n1=blocks.pop()
            blocks.append([(v1*n1+v2*n2)/(n1+n2),n1+n2])
    return np.concatenate([np.repeat(v,n) for v,n in blocks])

def hazards(tr,te,cols):
    def expand(g):
        raw=g[cols].to_numpy()
        times=np.tile(np.eye(5),(len(g),1))
        gap=np.repeat(g.g.to_numpy(),5)
        return np.column_stack([np.repeat(raw,5,axis=0),times,gap*times[:,0]])
    first=np.repeat(tr["first"].values,5)
    j=np.tile(np.arange(1,6),len(tr))
    active=(first==0)|(j<=first)
    y=(first==j).astype(float)
    m=expand(tr)[active]
    assert y[active].sum()==tr.risk.sum()
    h=fit(m,y[active],expand(te)).reshape(len(te),5)
    p=1-np.cumprod(1-h,axis=1)
    assert np.all(np.diff(p,axis=1)>=0)
    return p

def targets(g):
    j=np.arange(1,6)
    h=g["first"].to_numpy()[:,None]
    return ((h>0)&(h<=j)).astype(float)

def forecast(f,start="2017",stop="2023"):
    f=f[f.end<stop]
    outputs=[]
    sizes=[]
    for q,g in f[f.index>=start].groupby(lambda t:t.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        actual=targets(tr)
        matrices={"y":targets(g),"U":np.tile(actual.mean(axis=0),(len(g),1))}
        row=dict(q=str(q),n=len(tr),test=len(g),end=tr.end.max().date())
        for j in range(1,6):
            row["at_risk"+str(j)]=int(((tr["first"]==0)|(tr["first"]>=j)).sum())
            row["hits"+str(j)]=int((tr["first"]==j).sum())
        sizes.append(row)
        for name,cols in [("S",["down","g"]),("C",B+["g"])]:
            matrices[name+"hazard"]=hazards(tr,g,cols)
            for suffix,names in [("direct",cols),("range",cols+["range_day"])]:
                a=tr[names].values
                b=g[names].values
                p=np.column_stack([fit(a,y,b) for y in actual.T])
                matrices[name+suffix]=p
                if suffix=="direct":
                    matrices[name+"pava"]=np.array([pava(v) for v in p])
        z=pd.DataFrame({k+str(i+1):v[:,i] for k,v in matrices.items() for i in range(5)},index=g.index)
        z["end"]=g.end
        z["last_train_end"]=tr.end.max()
        outputs.append(z)
    return pd.concat(outputs),pd.DataFrame(sizes)

def matrix(z,key):
    return z[[key+str(i) for i in range(1,6)]].values
def metrics(z):
    true=matrix(z,"y")
    keep=[]
    t=pd.Timestamp.min
    for d,g in z.iterrows():
        if d>t:
            keep.append(g.y5)
            t=g.end
    rows=[]
    tests=[]
    for b in ["S","C"]:
        curves={}
        for k in ("direct","pava","range","hazard","U"):
            p=matrix(z,b+k if k!="U" else "U")
            a=(p-true)**2
            curves[k]=a
            rows.append(dict(base=b,method=k,inversions=int((np.diff(p,axis=1)<-1e-12).any(axis=1).sum()),
                average=a.mean(),**{f"d{j+1}":v for j,v in enumerate(a.mean(0))}))
        base=curves["direct"]
        new=curves["hazard"]
        gain=1-new[:,-1].sum()/base[:,-1].sum()
        avg=1-new.mean()/base.mean()
        v=pd.DataFrame(dict(direct=base[:,-1],hazard=new[:,-1]),index=z.index)
        yr=v.groupby(v.index.year).sum()
        annual=1-yr.hazard/yr.direct
        omit=(1-(v.hazard.sum()-yr.hazard)/(v.direct.sum()-yr.direct)).min()
        trim=paired(v.direct,v.hazard)["omit2"]
        better=all(new[:,-1].mean()<curves[k][:,-1].mean() and new.mean()<curves[k].mean() for k in ["pava","range","U"])
        good=bool(min(gain,avg)>=.01 and better and (annual>0).mean()>.5 and min(omit,trim)>0)
        enough=len(keep)>=100 and sum(keep)>=30 and len(annual)>=3
        tests.append(dict(id=b,asset="SOXS",n=len(z),separated=len(keep),separated_events=int(sum(keep)),
            skill=gain,mean_gain=avg,win_controls=better,min_year=omit,omit2=trim,
            pass_screen=bool(good and enough),outcome="BLOCKED" if not enough else ("EXPLORATORY" if good else "REJECTED"),
            **{str(i):v for i,v in annual.items()}))
    return pd.DataFrame(rows),pd.DataFrame(tests)
if __name__=="__main__":
    for folder in ("r178","r179"):
        Path(folder).mkdir(exist_ok=True)
    z,s=forecast(events())
    old=pd.read_csv(".local/r101-risk.csv",index_col="day",parse_dates=[0])
    assert z.index.equals(old.index) and z.y5.equals(old.y)
    assert np.allclose(z.Cdirect5,old.BG,atol=1e-11,rtol=0) and np.allclose(z.Sdirect5,old.DG,atol=1e-11,rtol=0)
    z.to_csv(".local/r179.csv",lineterminator="\n")
    write(s,"r178/training.csv")
    a,b=metrics(z)
    write(a,"r179/curves.csv")
    write(b,"r179/scores.csv")
    print(b.to_string(index=False))
    print(a[a.base=="S"].to_string(index=False))

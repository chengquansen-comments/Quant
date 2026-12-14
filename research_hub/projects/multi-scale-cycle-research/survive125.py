from barrier73 import states,pd,np,fit,Path,paired,write,bars
from premarket99 import observations
from morning101 import B

def panel(d,p,j):
    f=states(d,j)
    ix=d.index.get_indexer(f.index)
    f.index=d.index[ix+1]
    f["g"]=np.log(p.c/d.close.shift())
    t=d.index.to_series().diff().dt.days
    # exp(x)*1.00036 is remaining cover notional / prev close.
    f["P"]=np.log((np.exp(f.x)*1.00036-t*.05/365)/1.00036)-f.g
    f["Pz"]=f.P/(f.v*np.sqrt(5-j))
    valid=p.n.gt(0)&p.c.between(p.l,p.h)&p.l.gt(0)
    f=f[valid.reindex(f.index,fill_value=False)].dropna()
    assert (f.end>=f.index).all()
    return f
def forecast(f,first="2017",stop="2023",anchor="2016"):
    a=f[f.end<stop]
    rows=[]
    s=["x","z"]
    models=dict(U=[],S=s,C=B+s,SG=s+["g"],CG=B+s+["g"],P=["P"],PZ=["P","Pz"])
    for q,g in a[(a.index>=first)&(a.origin>=anchor)].groupby(lambda t:t.to_period("Q")):
        tr=a[a.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["origin","y","end"]].copy()
        z["n_train"]=len(tr)
        for name,c in models.items():
            z[name]=fit(tr[c].values,tr.y.values,g[c].values)
        rows.append(z)
    return pd.concat(rows)
def score(z,j):
    a=z.drop(columns=["origin","end","y","n_train"]).sub(z.y,axis=0).pow(2)
    y=a.groupby(a.index.year).sum()
    last=pd.Timestamp.min
    sep=[]
    for t,g in z.iterrows():
        if g.origin>=last:
            last=g.end
            sep.append(g.y)
    r=dict(id=f"age{j}",asset="SOXS",n=len(z),events=int(z.y.sum()),separated=len(sep),
        separated_events=int(sum(sep)),**a.mean().to_dict())
    enough=len(sep)>=100 and sum(sep)>=30
    good=True
    for b in ("S","C"):
        x=b+"G"
        gain=1-r[x]/r[b]
        annual=1-y[x]/y[b]
        omit=(1-(a[x].sum()-y[x])/(a[b].sum()-y[b])).min()
        p=paired(a[b],a[x])
        good=good and gain>=.01 and r[x]<r["U"] and (annual>0).mean()>.5 and min(omit,p["omit2"])>0
        r.update({b+"_gain":gain,b+"_min_year":omit,b+"_omit2":p["omit2"],b+"_vs_P":1-r[x]/r["P"],
            b+"_vs_PZ":1-r[x]/r["PZ"],**{b+str(i):v for i,v in annual.items()}})
    r.update(skill=r["C_gain"],pass_screen=bool(enough and good),
        outcome="BLOCKED" if not enough else ("EXPLORATORY" if good else "REJECTED"))
    return r
if __name__=="__main__":
    for k in ["r124","r125"]:
        Path(k).mkdir(exist_ok=True)
    d=bars()
    p=observations()
    audit=[]
    rows=[]
    for j in range(1,5):
        f=panel(d,p,j)
        past=f.P.le(0)
        audit.append(dict(age=j,original_alive=len(states(d,j)),available=len(f),past=past.sum(),
            past_and_hit=int(f.y[past].sum()),event_without_premarket_breach=int(f.y[~past].sum())))
        z=forecast(f)
        z.to_csv(f".local/r125-{j}.csv",lineterminator="\n")
        rows.append(score(z,j))
    a,b=pd.DataFrame(audit),pd.DataFrame(rows)
    write(a,"r124/coverage.csv")
    write(b,"r125/scores.csv")
    print(a.to_string(index=False))
    print(b[["id","n","separated_events","S_gain","C_gain","C_vs_PZ","S_vs_PZ","outcome"]].to_string(index=False))

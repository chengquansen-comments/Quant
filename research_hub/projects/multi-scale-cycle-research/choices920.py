"""Time-symmetric attribution and one-to-one timing checks of an economic observation."""
from wait916 import read,pd,np,out
from itertools import combinations
def choices(z):
    a=z.dropna(subset=["turn1","turn2","turn4","turn13"]).copy()
    a["eventual"]=a.turn1.where(a.turn1!=0,a.turn2.where(a.turn2!=0,a.turn4))
    a["twice"]=a.turn1.where(a.turn1==a.turn2,0)
    return a
def policy(x):
    first=x.turn1.ne(0);second=x.turn2.ne(0)
    wait=np.where(first,0,np.where(second,1,3))
    return [("initial",x.turn1,np.zeros(len(x),dtype=int)),("plus1",x.turn2,np.ones(len(x),dtype=int)),
            ("plus3",x.turn4,np.full(len(x),3)),("twice",x.twice,np.ones(len(x),dtype=int)),
            ("earliest",x.eventual,wait)]
def pair(pred,target):
    # Monotone pairing is optimal for absolute calendar distance with a one-month tolerance.
    n=len(pred);m=len(target)
    a=[[(0,0)]*(m+1) for _ in range(n+1)]
    path=np.zeros((n+1,m+1),int)
    for i in range(1,n+1):
        for j in range(1,m+1):
            options=[(a[i-1][j],1),(a[i][j-1],2)]
            gap=abs(pred[i-1].ordinal-target[j-1].ordinal)
            if gap<=1:
                u,v=a[i-1][j-1]
                options.append(((u+1,v-gap),3))
            a[i][j],path[i,j]=max(options)
    i=n;j=m;result=[]
    while i*j:
        k=path[i,j]
        if k==3:result.append((pred[i-1],target[j-1]))
        i-=int(k!=2);j-=int(k!=1)
    assert len(result)==a[n][m][0] and len(set(q for q,t in result))==len(result)==len(set(t for q,t in result))
    return list(reversed(result))
def costs(rec,x):
    return int(rec["miss"]+rec["false"])+rec["wait1"]*min(1,x)+rec["wait3"]*min(1,3*x)
def thresholds(r):
    result=[]
    for x,y in combinations(r,2):
        if x["axis"]!=y["axis"] or x["sample"]!=y["sample"]:continue
        for l,h in [(0.,1/3),(1/3,1.)]:
            a=costs(x,l)-costs(y,l);b=costs(x,h)-costs(y,h)
            if a*b>0 or a==b:continue
            t=l+(h-l)*a/(a-b)
            assert abs(costs(x,t)-costs(y,t))<1e-9
            result.append(dict(axis=x["axis"],sample=x["sample"],left=x["name"],right=y["name"],at=t))
    return pd.DataFrame(result).drop_duplicates()
def run():
    z=choices(read())
    shared=set.intersection(*(set(x.month) for _,x in z.groupby("axis")))
    records=[];status=[];timing=[];couples=[];changes=[]
    for k,g in z.groupby("axis"):
        g=g.sort_values("month")
        e=g[(g.turn1!=0)|(g.turn2!=0)|(g.turn4!=0)|(g.turn13!=0)].copy()
        e["rescinded"]=(e.turn1!=0)&(e.turn1!=e.turn2)
        e["restored"]=e.rescinded&(e.turn1==e.turn4)
        e["confirmed"]=e.turn13==e.eventual
        status.append(e[["axis","month","turn1","turn2","turn4","turn13","eventual","rescinded","restored","confirmed"]])
        for label,x in [("all",g),("before00",g[g.origin.dt.year<2000]),("since00",g[g.origin.dt.year>=2000]),
                       ("since15",g[g.origin.dt.year>=2015]),("shared",g[g.month.isin(shared)])]:
            if not len(x):continue
            for n,p,d in policy(x):
                hit=(p!=0)&(p==x.turn13)
                false=(p!=0)&(p!=x.turn13)
                miss=(x.turn13!=0)&(p!=x.turn13)
                rec=dict(axis=k,sample=label,name=n,n=len(x),issued=p.ne(0).sum(),stable=hit.sum(),
                    false=false.sum(),miss=miss.sum(),wait0=(hit&(d==0)).sum(),wait1=(hit&(d==1)).sum(),wait3=(hit&(d==3)).sum())
                records.append(rec)
                for w in [0.,.10,.25,.5,1.]:
                    timing.append(dict(axis=k,sample=label,name=n,delay_cost=w,total=costs(rec,w)))
                if label=="all":
                    for sign in [-1,1]:
                        alarms=x.loc[p==sign,"month"].tolist();targets=x.loc[x.turn13==sign,"month"].tolist()
                        waits=dict(zip(x.month,d))
                        for q,t in pair(alarms,targets):
                            issued=q+int(waits[q])+1
                            assert issued>=t
                            couples.append(dict(axis=k,name=n,sign=sign,predicted=q,target=t,report=issued,
                                             error=q.ordinal-t.ordinal,delay=issued.ordinal-t.ordinal))
            for d in [2,4]:
                p=x.turn1;u=x["turn"+str(d)];y=x.turn13
                first=(p!=0)&(p==y);after=(u!=0)&(u==y)
                changes.append(dict(axis=k,sample=label,wait=d-1,old=first.sum(),new=after.sum(),
                    added=(~first&after).sum(),lost=(first&~after).sum(),
                    extra_false=((u!=0)&(u!=y)&(p!=u)).sum(),removed_false=((p!=0)&(p!=y)&(p!=u)).sum()))
    out(pd.concat(status,ignore_index=True),"r917/lifecycle.csv")
    rec=pd.DataFrame(records)
    out(rec,"r917/policies.csv")
    out(pd.DataFrame(changes),"r918/switch.csv")
    out(pd.DataFrame(timing),"r919/delay.csv")
    out(thresholds(records),"r919/cross.csv")
    p=pd.DataFrame(couples)
    out(p,"r920/pairs.csv")
    g=p.groupby(["axis","name"]).agg(loose=("sign","size"),same=("error",lambda x:x.eq(0).sum()),
                  min_delay=("delay","min"),median_delay=("delay","median")).reset_index()
    f=g.merge(rec[rec["sample"]=="all"],on=["axis","name"])
    assert (f.loose>=f.stable).all()
    out(f[["axis","name","issued","stable","loose","same","min_delay","median_delay"]],"r920/summary.csv")
if __name__=="__main__":run()

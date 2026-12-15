"""SCE release-clock diagnostics. Sources and mandatory data attribution in design874.md and each report."""
from sce875 import raw,pd,np,out
from fx727 import frame
from turn422 import corr
from sequence518 import confirm
from itertools import permutations
axes=["U","P","R","C"]
def build():
    register=pd.read_csv("r874/calendar.csv",parse_dates=["known","released"]).query("status=='candidate'")
    register.index=pd.PeriodIndex(register.month,freq="M")
    levels=raw().join(register[["known","released"]]).dropna()
    first=levels.index.min()
    last=pd.Period("2026-11")
    u=levels.reindex(pd.period_range(first,last-2,freq="M"))
    assert u.notna().all().all() and (u.known.values<(u.index+3).start_time.values).all()
    moves=u[axes+["D"]].diff(3)
    moves.index+=2
    v=frame("r860/panel.csv")[["business","real","total","ip","infl","m","c","slope"]]
    return moves.join(v)
def correlations(x):
    rows=[]
    for a,b in permutations(axes,2):
        for h in [0,3,6]:
            part=pd.DataFrame(dict(x=x[a],y=x[b].shift(-h),previous=x[b])).dropna()
            g=part[((part.index+h).year<2020)|(part.index.year>2021)]
            rows.append(dict(source=a,target=b,h=h,n=len(part),raw=corr(part,0),partial=corr(part,1) if h else None,
               clean=corr(g,1) if h else corr(g,0)))
    out(pd.DataFrame(rows),"r876/pairs.csv")
def changes(x):
    rows=[]
    for band in [0.,.1,.25]:
        states,events=confirm(x[axes],{k:band for k in axes})
        for a,b in permutations(axes,2):
            possible=valid=early=late=same=whole=0
            seen=set()
            for sign,t in [(1,"+"),(-1,"-")]:
                for i in events[a+t]:
                    if states[b][i]!=-sign:continue
                    possible+=1
                    if i+9>=len(x):continue
                    if not x[[a,b]].iloc[i:i+10].notna().all().all():continue
                    valid+=1
                    j=next((j for j in events[b+t] if i<j<=i+9),None)
                    if j is None:continue
                    if j-i<=2:late+=1
                    if j-i==3:same+=1
                    if j-i>3:early+=1;seen.add(j)
                    if j-i>5:whole+=1
            rows.append(dict(source=a,target=b,band=band,possible=possible,complete=valid,late=late,same=same,early=early,
                   distinct=len(seen),full=whole,unseen=valid-early-late-same))
    out(pd.DataFrame(rows),"r877/turns.csv")
def banks(x):
    rows=[]
    for source in ["C","D"]:
        for k in ["business","real","total","c"]:
            for h in [0,5]:
                z=pd.DataFrame(dict(signal=x[source],target=x[k].shift(-h),m=x.m,i=x.ip,p=x.infl))
                if h:z["own"]=x[k]
                z=z.dropna()
                after=z[((z.index+h).year<2020)|(z.index.year>2021)]
                rows.append(dict(source=source,k=k,h=h,n=len(z),rank=corr(z,0),controlled=corr(z,1),clean=corr(after,1)))
    out(pd.DataFrame(rows),"r878/banks.csv")
if __name__=="__main__":
    x=build();correlations(x);changes(x);banks(x)

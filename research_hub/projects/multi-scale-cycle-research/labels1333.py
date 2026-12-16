"""Hold the published probability fixed. Compare two definitions of the future label."""
from clock1332 import data,fit,pd,np,out
def run():
    src=data()
    actual=pd.read_csv("r1332/actual.csv",parse_dates=["origin"])
    excluded=set(actual[actual.days>0].origin)
    a=src[(src.axis=="credit")&~src.origin.isin(excluded)]
    first=pd.read_csv("r1332/first.csv",parse_dates=["origin","version","month_version"])
    first=first[first.status.eq("ok")&first.late.notna()].copy()
    rows=[];logs=[]
    for (w,h),v in a.groupby(["w","h"]):
        p=fit(v,"credit",w,h)
        if p is None:continue
        z=p.merge(first[["origin","w","h","version","month_version","positive","opposite","late"]],on=["origin","w","h"],validate="one_to_one")
        assert len(z)==len(p)
        assert (z.mature==z.month_version).all() and (z.version>z.origin).all() and z.late.gt(1.e-10).eq(z.y).all()
        logs.append(z)
        for timing,d in [("all",z),("passed",z[z.days<=0]),("ahead",z[z.days>0])]:
            if not len(d):continue
            info=dict(w=w,h=h,timing=timing,n=len(d),changed=d.opposite.sum(),early=d.positive.sum(),late=d.y.sum(),
                    to_positive=((d.y==1)&(d.positive==0)).sum(),to_nonpositive=((d.y==0)&(d.positive==1)).sum())
            for label,y in [("first",d.positive),("later",d.y)]:
                loss=d[["U","S","Sx","C","Cx","current","flat"]].sub(y,axis=0).pow(2).mean()
                info.update({label+"_"+k:q for k,q in loss.items()})
                info.update({label+"_"+k+"_gain":1-loss[k+"x"]/loss[k] for k in ["S","C"]})
                info[label+"_correct"]=d.Cx.ge(.5).eq(y).sum()
            rows.append(info)
    out(pd.DataFrame(rows),"r1333/paired.csv")
    out(pd.concat(logs,ignore_index=True),"r1333/probabilities.csv")
if __name__=="__main__":run()

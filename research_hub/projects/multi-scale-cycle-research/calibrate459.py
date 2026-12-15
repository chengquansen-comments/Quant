"""US-ROLL-CARRY v1 calibration, deterministic cohort checks and revision audit."""
from carry458 import history,source,growth,delta,np,pd
from turn422 import out
def describe(z):
    b=(z.S-z.y)**2
    d=dict(n=len(z),events=int(z.y.sum()),expected=z.S.mean(),realized=z.y.mean(),brier=b.mean(),
            updated_events=int(z.updated.sum()),changed=int(z.updated.ne(z.y).sum()))
    if len(z):
        for k in ["U","B","F"]:d["vs_"+k]=1-b.sum()/((z[k]-z.y)**2).sum()
        d["updated_loss"]=((z.S-z.updated)**2).mean()
    return d
def main():
    a,_=source()
    z=pd.read_csv(".local/r457.csv")
    z=z[(z.axis=="g")&(z.h==2)].copy()
    z.index=pd.PeriodIndex(z.origin,freq="Q")
    assert z.index.is_unique and len(z)==178
    latest=a.columns[-1]
    x=400*np.log(a[latest]/a[latest].shift())
    m=(x+x.shift()-x.shift(2)-x.shift(3))/2
    d=np.sign(m)
    z["updated"]=[int(d[q-1]==d[q] and d[q]!=d[q+1]==d[q+2]) for q in z.index]
    z["different_origin"]=[d[q-1]!=r.sign for q,r in z.iterrows()]
    z["same_start_event"]=[int(d[q]==r.sign and d[q+1]==d[q+2]==-r.sign) for q,r in z.iterrows()]
    groups=[("all",z),("initial_positive",z[z.sign==1]),("initial_negative",z[z.sign==-1])]
    groups.extend(("phase_"+str(j),z[z.index.asi8%3==j]) for j in range(3))
    groups.extend(("decade_"+str(y),g) for y,g in z.groupby((z.index.year//10)*10))
    groups.extend(("decile_"+str(j),z[np.floor(z.S*10)==j]) for j in range(10))
    summary=pd.DataFrame([dict(sample=n,**describe(g)) for n,g in groups])
    out(summary,"r459/calibration.csv")
    blocks=[]
    for k in ("B","F"):
        base=(z[k]-z.y)**2
        d=base-(z.S-z.y)**2
        for start in range(z.index.min().year,z.index.max().year-2):
            mask=(z.index.year>=start)&(z.index.year<start+4)
            blocks.append(dict(model=k,first=start,n=mask.sum(),benefit=d[mask].sum(),retained=d[~mask].sum()/base[~mask].sum()))
    out(pd.DataFrame(blocks),"r459/years.csv")
    out(z[["origin","y","S","updated","different_origin","same_start_event"]],"r459/revision.csv")
    print(summary.round(3).to_string(index=False))
    print(pd.crosstab(z.y,z.updated))
if __name__=="__main__":main()

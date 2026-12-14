from corp252 import load,pd,np,Path,write,bars
from itertools import combinations
def audit():
    ix=bars().index
    out=[]
    months=[]
    for n,keys,g in load():
        for year,a in g.groupby(g.index.year):
            i=a.origin_id
            dates=np.sort(a.touch_id.dropna().unique())
            group=pd.Series((np.diff(dates,prepend=-10)>5).cumsum(),index=dates)
            for m in keys:
                loss=a.y-a[m]
                top=loss.groupby(a.touch_id.map(group)).sum().nlargest(2).index
                mask=i.lt(-1)
                for j in top:
                    d=dates[group.eq(j)]
                    mask|=(i+1<=max(d))&(i+5>=min(d))
                out.append(dict(ref=n,year=year,model=m,n=len(a),bias=loss.mean(),removed=mask.sum(),
                    removed_hits=int(a.y[mask].sum()),removed_negative=int((1-a.y[mask]).sum()),
                    after=loss[~mask].mean(),start1=ix[int(min(dates[group.eq(top[0])]))].date(),
                    start2=ix[int(min(dates[group.eq(top[1])]))].date()))
                for count in (1,2):
                    choices=list(combinations(sorted(set(a.index.month)),count))
                    scores=np.array([loss[~a.index.month.isin(v)].mean() for v in choices])
                    months.append(dict(ref=n,year=year,model=m,drop=count,n=len(choices),low=scores.min(),
                        high=scores.max(),low_months="+".join(map(str,choices[np.argmin(scores)])),
                        high_months="+".join(map(str,choices[np.argmax(scores)])),positive=(scores>0).sum()))
    return pd.DataFrame(out),pd.DataFrame(months)
if __name__=="__main__":
    Path("r254").mkdir(exist_ok=True)
    a,b=audit()
    write(a,"r254/paths.csv")
    write(b,"r254/months.csv")
    print(a[a.model=="DG"].to_string(index=False))
    print(b[(b.year==2026)&b.model.isin(["DG","PZ","CG"])].to_string(index=False))

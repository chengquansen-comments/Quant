"""Monthly prices, month-end macro clock. Run after MONTHLY-TURN."""
from assets425 import data
from monthly441 import axes,panel
from turn422 import rolling,out,pd,np,valid,metrics
def sample(series,macro):
    groups=series.index.to_series().groupby(series.index.to_period("M"))
    times={k:g.iloc[2] for k,g in groups if len(g)>=3}
    rows=[]
    for m in sorted(times):
        if m-12 not in times or m+1 not in times or m-1 not in macro.index:continue
        old,previous,anchor,end=[times[m+j] for j in [-12,-1,0,1]]
        if series.loc[old:end].isna().any():continue
        def stats(l,r):
            d=series.loc[l:r].diff().iloc[1:]
            assert d.notna().all()
            return d.sum(),np.log(np.sqrt(d.pow(2).mean()))
        trend,risk=stats(previous,anchor)
        annual,longrisk=stats(old,anchor)
        y,vol=stats(anchor,end)
        assert (m-1).end_time<anchor<end
        rows.append(dict(origin=m,start=anchor.date(),end=end.date(),mature=m+1,trend=trend,risk=risk,
                   annual=annual,longrisk=longrisk,gain=y,vol=vol,**macro.loc[m-1,axes+["slope"]].to_dict()))
    return pd.DataFrame(rows).set_index("origin")
def main():
    price=data()
    f=panel()
    all={k:sample(s,f) for k,s in price.items()}
    for n,y in [(442,"gain"),(443,"vol")]:
        rows=[];panels=[];years=[]
        for k,g in all.items():
            a=g.assign(y=g[y])
            z=rolling(a,["trend" if y=="gain" else "risk"],["trend","risk","annual","longrisk","slope"],axes,36,False)
            assert len(z)>0 and (z["last"]<z.origin).all()
            z["start"]=a.start.loc[z.origin].values
            z["end"]=a.end.loc[z.origin].values
            z["training_end"]=a.end.loc[z["last"]-1].values
            assert (z.training_end<z.start).all()
            panels.append(z.assign(asset=k))
            r=metrics(z);ab=metrics(z,1)
            eligible=len(z)>=48 and r["years"]>=5
            ok=eligible and valid(r) and valid(ab)
            rows.append(dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=ok,
               outcome="EXPLORATORY" if ok else "REJECTED" if eligible else "BLOCKED",**r,
               **{"mae_"+key:v for key,v in ab.items() if key not in ["first","final","years"]}))
            for year,x in z.groupby(z.origin.dt.year):
                losses=x[["S","C","Sx","Cx","U"]].sub(x.y,axis=0).pow(2)
                years.append(dict(asset=k,year=year,n=len(x),**losses.mean().to_dict()))
        s=pd.DataFrame(rows)
        out(s,f"r{n}/scores.csv")
        out(pd.DataFrame(years),f"r{n}/annual.csv")
        out(pd.concat(panels,ignore_index=True),f".local/asset{n}.csv")
        print(n,s[["id","n","S_gain","C_gain","C_trim","mae_C_gain","outcome"]].round(3).to_string(index=False))
if __name__=="__main__":main()

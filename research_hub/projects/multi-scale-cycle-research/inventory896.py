"""US-INVENTORY-CLOCK 1.0. Full-precision stock, ratio and implied nominal change uncertainty."""
from bank862 import archives,urls,Extension,monthly,pd,np,out,clock,corr,frame,axes
def data():
    pages=archives()
    for name in urls():
        if "rev" not in name:pages[pd.Period(name[:7],freq="M")]=(Extension(),name,"published")
    checks=pd.read_csv("r437/months.csv").set_index("vintage").sha256
    source={}
    for v,meta in sorted(pages.items()):
        if v+1>clock[-1]:continue
        raw,info=monthly(v,meta,["ISRATIOx","BUSINVx","INDPRO","CPIAUCSL","BAA","AAA","FEDFUNDS","BUSLOANS"])
        assert info["sha256"]==checks.at[str(v)]
        source[v+1]=raw
    rows=[]
    for t in clock:
        if t not in source:continue
        e=t-3
        f=source[t]
        d=f.reindex(pd.period_range(e-3,e,freq="M"))
        last=f[["ISRATIOx","BUSINVx"]].dropna().index.max()
        entry=dict(t=t,observed=e,last=last,fast=last>=t-2,available=d[["ISRATIOx","BUSINVx"]].gt(0).all().all())
        if entry["available"]:
            assert np.max(abs(d.ISRATIOx*100-np.round(d.ISRATIOx*100)))<1e-7
            a,b=d.iloc[0],d.iloc[-1]
            growth=100*np.log(b.BUSINVx/a.BUSINVx)
            ratio=100*np.log(b.ISRATIOx/a.ISRATIOx)
            lower=growth-100*np.log((b.ISRATIOx+.005)/(a.ISRATIOx-.005))
            upper=growth-100*np.log((b.ISRATIOx-.005)/(a.ISRATIOx+.005))
            entry.update(inventory=growth,ratio=ratio,sales=growth-ratio,sales_low=lower,sales_high=upper,
                sales_sign=int(lower>0)-int(upper<0),same_ip=100*np.log(b.INDPRO/a.INDPRO),
                same_infl=100*np.log(b.CPIAUCSL/a.CPIAUCSL),same_c=b.BAA-b.AAA-a.BAA+a.AAA,
                same_m=b.FEDFUNDS-a.FEDFUNDS,same_business=100*np.log(b.BUSLOANS/a.BUSLOANS))
            if t+12 in source:
                later=source[t+12].reindex(d.index)
                if later[["ISRATIOx","BUSINVx"]].gt(0).all().all():
                    entry.update(new_ratio=100*np.log(later.ISRATIOx.iloc[-1]/later.ISRATIOx.iloc[0]),
                        new_stock=100*np.log(later.BUSINVx.iloc[-1]/later.BUSINVx.iloc[0]))
        rows.append(entry)
    panel=pd.DataFrame(rows).set_index("t").reindex(clock)
    out(panel.reset_index(names="t"),"r894/history.csv")
    return panel
def relative(f):
    groups=[];lead=[]
    for name,v in [("all",f),("reconstructed",f.loc[:"2015-01"]),("published",f.loc["2015-02":])]:
        for sign,a in v.groupby(np.sign(v.ratio)):
            groups.append(dict(era=name,sign=sign,n=len(a),years=a.index.year.nunique(),inventory_up=a.inventory.gt(0).sum(),
                     sales_up=a.sales.gt(0).sum(),sales_down=a.sales.lt(0).sum(),confirmed_down=a.sales_high.lt(0).sum(),
                     confirmed_up=a.sales_low.gt(0).sum(),uncertain=a.sales_sign.eq(0).sum(),
                     both=((a.inventory>0)&(a.sales_high<0)).sum(),denominator=(a.sales.abs()>a.inventory.abs()).sum(),
                     credit=a.same_business.median(),infl=a.same_infl.median()))
        for k in axes+["business"]:
            for h in [0,5]:
                for measure in ["ratio","inventory","sales"]:
                    # shift full calendar first to retain complete label coverage at the subperiod boundary.
                    target=f[k].shift(-h) if h else f["same_"+k]
                    a=pd.DataFrame(dict(x=v[measure],y=target.reindex(v.index)))
                    if h:a["prior"]=v[k]
                    a=a.dropna()
                    d=a[((a.index+h).year<2020)|(a.index.year>2021)]
                    lead.append(dict(era=name,target=k,h=h,signal=measure,n=len(a),rank=corr(a,0),
                         partial=corr(a,1) if h else None,ex=corr(d,1) if h else corr(d,0)))
    out(pd.DataFrame(groups),"r895/states.csv")
    out(pd.DataFrame(lead),"r896/lead.csv")
def revisions(f):
    rows=[]
    for name,g in [("all",f),("published",f.loc["2015-02":])]:
        for k,l in [("ratio","new_ratio"),("inventory","new_stock"),("sales","updated_sales")]:
            t=g.assign(updated_sales=g.new_stock-g.new_ratio)[[k,l]].dropna()
            d=t[k]-t[l]
            rows.append(dict(era=name,k=k,n=len(t),opposite=(t[k]*t[l]<0).sum(),
               any_change=(np.sign(t[k])!=np.sign(t[l])).sum(),median=d.abs().median(),largest=d.abs().max(),
               peak=d.abs().idxmax()))
    out(pd.DataFrame(rows),"r901/revisions.csv")
if __name__=="__main__":
    z=data().join(frame("r860/panel.csv")[axes+["business"]])
    relative(z)
    revisions(z)

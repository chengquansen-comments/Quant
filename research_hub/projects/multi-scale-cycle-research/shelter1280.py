"""SHELTER-DIFFERENTIAL 1.0. Same-edition relative price movement; not a shelter contribution."""
from oil1178 import pd,np,out,archives,rates,urls,monthly,Extension
indicators={"P":"CPIAUCSL","housing_ex":"CUSR0000SA0L2","medical_ex":"CUSR0000SA0L5",
            "services":"CUSR0000SAS","goods":"CUSR0000SAC","I":"INDPRO","oil":"OILPRICEx"}
def growth(frame,k,end,h):
    a=frame[indicators[k]].reindex(pd.period_range(end-h,end,freq="M"))
    return 100*np.log(a.iloc[-1]/a.iloc[0]) if a.gt(0).all() else np.nan
def run():
    pages=archives()
    for n in urls():
        if "rev" not in n:pages[pd.Period(n[:7],freq="M")]=(Extension(),n,"published")
    lock=pd.read_csv("r437/months.csv",index_col="vintage")
    rows=[];cache={}
    for v,meta in sorted(pages.items()):
        if v>pd.Period("2026-10"):continue
        d,r=monthly(v,meta,rates+list(indicators.values()))
        assert r["sha256"]==lock.loc[str(v),"sha256"]
        d=d.reindex(columns=rates+list(indicators.values()))
        cache[v]=d
        e=v-1
        row=dict(asof=v,origin=v+1,end=e,era=meta[-1])
        for col in indicators:
            row[col]=growth(d,col,e,3);row[col+"_old"]=growth(d,col,e-3,3)
        for lab,k in [("housing","housing_ex"),("medical","medical_ex")]:
            row[lab]=row["P"]-row[k];row[lab+"_old"]=row["P_old"]-row[k+"_old"]
            p=d["CPIAUCSL"];q=d[indicators[k]]
            if np.isfinite(row[lab]):
                # Conservative spread under 0.1/0.001 quotation grids. Not a correction.
                r1=.05 if e<pd.Period("2007-01") else .0005
                def endpoint(a):
                    return 100*np.log((p[e]+a)/(p[e-3]-a))-100*np.log((q[e]-a)/(q[e-3]+a))
                row[lab+"_lo"]=endpoint(-r1);row[lab+"_hi"]=endpoint(r1)
        row["services_diff"]=row["services"]-row["goods"]
        rows.append(row)
    v=pd.DataFrame(rows)
    out(v,"r1279/panel.csv")
    support=[];rev=[]
    for lab,k in [("housing","housing_ex"),("medical","medical_ex")]:
        for period,g in [("all",v),("published",v[v.era=="published"])]:
            z=g.dropna(subset=[lab,"services_diff","oil"])
            support.append(dict(channel=lab,period=period,n=len(z),positive=sum(z[lab]>0),negative=sum(z[lab]<0),
                    uncertain=sum((z[lab+"_lo"]<=0)&(z[lab+"_hi"]>=0)),
                    service_same=sum(z[lab]*z.services_diff>0),oil_rank=z[lab].rank().corr(z.oil.rank())))
        for date,r in v.dropna(subset=[lab]).iterrows():
            for h in [1,12]:
                w=r["asof"]+h
                if w not in cache:continue
                d=cache[w];z=growth(d,"P",r.end,3)-growth(d,k,r.end,3)
                if not np.isfinite(z):continue
                rev.append(dict(channel=lab,delay=h,origin=r.origin,first=r[lab],revised=z,flip=r[lab]*z<0,gap=z-r[lab]))
    out(pd.DataFrame(support),"r1280/support.csv")
    out(pd.DataFrame(rev),"r1280/changes.csv")
    print(pd.DataFrame(support).round(4).to_string(index=False))
if __name__=="__main__":run()

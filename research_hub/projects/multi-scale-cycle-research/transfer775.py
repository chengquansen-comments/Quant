"""US-SPF-TRANSFER 1.0. No classification of true macro alarms in investment forecasts."""
from market770 import calendar,names,pd,np,out,qend
from turn422 import rolling,metrics,valid
from timing764 import cut
def scoring(d,r,key,binary):
    a=d.assign(y=r[key].shift(-1),mature=d.index+2,previous=r[key].shift(),annual=r[key].rolling(4).sum().shift(),
              rms=np.sqrt((r[key]**2).rolling(4).mean()).shift())
    s=["previous","annual","rms"]
    c=s+["gknown","pknown","gnext","pnext","sign","age","mean_ahead","flat_ahead","mean_action","flat_action"]
    if binary:a.y=(a.y>0).astype(float).where(a.y.notna())
    z=rolling(a[a.mature<=qend],s,c,["up","down"],40,binary)
    assert (z["last"]<z.origin).all()
    z["action"]=a.alarm.loc[z.origin].values
    stats={};ok=True;summary=[]
    up,down=[int(((z.action==v)&((z.action.shift()!=v)|z.origin.ne(z.origin.shift()+1))).sum()) for v in [1,-1]]
    for power in ([2] if binary else [2,1]):
        m=metrics(z,power)
        ok &= valid(m)
        if not binary:
            m["zero"]=z.y.abs().pow(power).mean()
            ok &= max(m["Sx"],m["Cx"])<m["zero"]
        if power==2:ok &= min(m["S_gain"],m["C_gain"])>=.01
        for b in ["S","C"]:
            base=z.y.sub(z[b]).abs().pow(power)
            delta=base-z.y.sub(z[b+"x"]).abs().pow(power)
            v=delta.rolling(4).sum().values
            _,i,j=max((v[i]+v[j],i,j) for i in range(3,len(z)-4) for j in range(i+4,len(z)))
            keep=np.ones(len(z),dtype=bool)
            keep[i-3:i+1]=False;keep[j-3:j+1]=False
            def ex(yr):return (z.mature.dt.year<yr)|(z.origin.dt.year>yr+1)
            info={}
            for lab,p in [("ex08",ex(2008)),("both",ex(2008)&ex(2020)),("before",z.origin<cut),
                          ("after",z.origin>=cut),("blocks",keep)]:
                gain=delta[p].sum()/base[p].sum()
                info[lab]=gain;ok &= gain>0
            summary.append(dict(key=key,binary=binary,power=power,base=b,first=z.origin[i],last=z.origin[j],
                       total=delta.sum(),up=delta[z.action==1].sum(),down=delta[z.action==-1].sum(),
                       none=delta[z.action==0].sum(),**info))
        if power==2:stats.update(m)
        else:stats.update({"mae_"+k:v for k,v in m.items() if k not in ["first","final","years"]})
    enough=len(z)>=100 and stats["years"]>=20 and min(up,down)>=12
    if binary:enough &= min(z.y.sum(),len(z)-z.y.sum())>=30
    return dict(id=key,asset=key,n=len(z),skill=stats["C_gain"],pass_screen=bool(ok and enough),
         outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",up=up,down=down,**stats),z.assign(id=key),summary
def overlap(d,r):
    w=pd.read_csv("r762/windows.csv").query("k=='g'").set_index("q")
    w.index=pd.PeriodIndex(w.index,freq="Q")
    x=d[(d.sign==-1)&(d.index+2<=qend)].copy()
    x["group"]=np.select([x.mean_ahead.eq(1)&x.spf_ahead.eq(1),x.spf_ahead.eq(1),x.mean_ahead.eq(1)],
          ["both","spf_only","mean_only"],default="neither")
    x["truth"]=w.y
    x["market"]=r.market.shift(-1)
    x["excess"]=x.market-r.market.expanding().mean().shift(2)
    out(x[["group","truth","market","excess"]].reset_index(),"r774/pairs.csv")
    out(x.groupby("group").agg(n=("market","size"),mean=("excess","mean"),med=("excess","median"),
              higher=("excess",lambda x:(x>0).sum()),macro=("truth","count"),hit=("truth","sum")).reset_index(),"r774/summary.csv")
def mechanical():
    from getspf426 import root
    s=pd.read_excel(root/"medianGrowth.xlsx",sheet_name="RGDP")
    s.index=pd.PeriodIndex.from_fields(year=s.YEAR,quarter=s.QUARTER,freq="Q")
    sp=25*np.log1p(s.iloc[:,2:7]/100)
    f=pd.read_csv("r762/windows.csv").query("k=='g' and spf_ahead==1")
    rows=[]
    for v in f.itertuples():
        t=pd.Period(v.q);h=int(v.spf_lead)
        path=sp.loc[t].to_numpy()
        reference=np.array([v.p0,v.p1,v.p2,v.p3,path[0]])
        sign=-v.sign
        for j in [h,h+1]:
            new=path[j];old=reference[j]
            assert sign*(new-old)>0
            rows.append(dict(t=t,direction=sign,lead=h,second=int(j>h),economic=t+j,
                            incoming=new,base=old,known=j<4,change=new-old,
                            flat_agrees=sign*(path[0]-old)>0,
                            average_agrees=j<4 and sign*(reference[:4].mean()-old)>0))
    out(pd.DataFrame(rows),"r775/base.csv")
if __name__=="__main__":
    d,r=calendar()
    records=[]
    for i in [771,772]:
        rows=[];panels=[]
        for key in names:
            e,z,u=scoring(d,r,key,i==772)
            records+=u;rows.append(e);panels.append(z)
        f=pd.DataFrame(rows)
        print(i,f[["id","n","up","down","S_gain","C_gain","outcome"]].round(4).to_string(index=False))
        out(f,f"r{i}/scores.csv")
        out(pd.concat(panels,ignore_index=True),f"r{i}/predictions.csv")
    out(pd.DataFrame(records),"r773/stability.csv")
    overlap(d,r)
    mechanical()

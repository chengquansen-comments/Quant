"""US-SPF-REAL 1.0. Distinct physical horizons and no annual label overlap in training."""
from real934 import forecasts,assets,pd,np,out
from turn422 import rolling,metrics,valid
controls=["nom3","nom_delta","infl3","infl_delta"]
extra=["r3PGDP","r3PGDP_update"]
def test(x,k,s,c,annual):
    a=x[x.mature<=pd.Period("2026Q3")].dropna(subset=c+extra+["y"])
    z=rolling(a,s,c,extra,40,False)
    assert (z["last"]<z.origin).all()
    rows=[];ok=True;r={}
    for p in [2,1]:
        v=metrics(z,p)
        v["zero"]=abs(z.y).pow(p).mean()
        ok &= valid(v) and max(v["Sx"],v["Cx"])<v["zero"]
        if p==2:ok &= min(v["S_gain"],v["C_gain"])>=.01
        for key in ["S","C"]:
            ref=z.y.sub(z[key]).abs().pow(p)
            d=ref-z.y.sub(z[key+"x"]).abs().pow(p)
            def omit(yr):return (z.origin.dt.year>yr+1)|(z.mature.dt.year<yr)
            flags=[("before",z.origin<pd.Period("1999Q2")),("after",z.origin>=pd.Period("1999Q2")),
                   ("ex08",omit(2008)),("exboth",omit(2008)&omit(2020))]
            if annual:flags+=[("phase"+str(i),z.origin.array.asi8%4==i) for i in range(4)]
            for tag,q in flags:
                value=d[q].sum()/ref[q].sum()
                rows.append(dict(k=k,p=p,base=key,sample=tag,n=q.sum(),gain=value))
                ok &= value>0
        if p==2:r.update(v)
        else:r.update({"mae_"+j:n for j,n in v.items() if j not in ["first","final","years"]})
    sufficient=len(z)>=100 and r["years"]>=20
    return dict(id=k,asset=k,n=len(z),skill=r["C_gain"],pass_screen=bool(ok and sufficient),
         outcome="BLOCKED" if not sufficient else "EXPLORATORY" if ok else "REJECTED",**r),z.assign(k=k),rows
def residuals(f):
    d=f.dropna(subset=controls+extra)
    results=[]
    for k in extra:
        for t in d.index[40:]:
            hist=d[d.index<t]
            mat=np.column_stack([np.ones(len(hist)),hist[controls].values])
            rhs=hist[k].values
            reg=np.linalg.lstsq(mat,rhs,rcond=None)[0]
            fitted=np.r_[1.,d.loc[t,controls].to_numpy(float)]@reg
            results.append(dict(q=t,indicator=k,n=len(hist),value=d.at[t,k],linear=fitted,residual=d.at[t,k]-fitted,
                  raw_spread=d.at[t,"aggregation" if k.endswith("update") else "spread"],
                  fitted_error_std=(rhs-mat@reg).std(),response_std=rhs.std()))
    v=pd.DataFrame(results)
    out(v,"r937/residuals.csv")
    summary=[]
    for k,a in v.groupby("indicator"):
        summary.append(dict(k=k,n=len(a),median_error_bp=100*a.residual.abs().median(),
                           total_std=a.value.std(),remaining_std=a.residual.std(),correlation=a.value.corr(a.linear),
                           residual_ratio=a.residual.var()/a.value.var(),median_train_ratio=(a.fitted_error_std/a.response_std).median()))
    out(pd.DataFrame(summary),"r937/span.csv")
if __name__=="__main__":
    x=forecasts()
    r=assets()
    stability=[]
    for i,labels in [(935,["g","p"]),(936,["market","Chips","Banks","Oil","Gold"])]:
        rows=[];panels=[]
        for k in labels:
            if i==935:
                other="p" if k=="g" else "g"
                f=x.assign(mature=x.index+5,y=x[k+"target"]-x[k+"forecast"])
                s=[k+"year",k+"forecast"];c=s+[other+"year",other+"forecast"]+controls
            else:
                v=r[k].rolling(3).sum()*100
                q=v[v.index.month%3==0].copy()
                q.index=q.index.asfreq("Q")
                f=x.assign(mature=x.index+2,y=q.shift(-1),prev=q.shift(),year=q.rolling(4).sum().shift())
                s=["prev","year"];c=s+["gyear","pyear","gnext"]+controls
            g,z,part=test(f,k,s,c,i==935)
            rows.append(g);panels.append(z);stability+=part
        table=pd.DataFrame(rows)
        print(i,table[["id","n","S_gain","C_gain","S_ex","C_ex","outcome"]].round(5).to_string(index=False))
        out(table,f"r{i}/scores.csv");out(pd.concat(panels,ignore_index=True),f"r{i}/predictions.csv")
    residuals(x)
    out(pd.DataFrame(stability),"r938/timing.csv")

from signals21 import pd,np,Path,write
def calculate(k):
    z=pd.read_csv(f".local/r163-{k}.csv",index_col=0,parse_dates=[0])
    qs=pd.read_csv("r163/pinball.csv")
    rows=[]
    for period,g in [("base",z.iloc[:1024]),("late",z.iloc[1024:])]:
        for model in ["C","HAR"]:
            x=model+"x"
            for group,u in [("all",g),("weekday",g[g.weekend==0]),("weekend",g[g.weekend==1])]:
                e=u.y-u[model]
                delta=u[x]-u[model]
                gain=2*e*delta-delta**2
                assert np.allclose(gain,e**2-(u.y-u[x])**2,rtol=0,atol=1e-12)
                a=u.y-u[model+"90"]
                b=u.y-u[x+"90"]
                forced=(a>0)&(e>0)&(delta<0)
                assert (gain[forced]<0).all()
                under=.9*(a.clip(lower=0)-b.clip(lower=0)).mean()
                over=.1*((-a).clip(lower=0)-(-b).clip(lower=0)).mean()
                r=qs[(qs.asset==k)&(qs.model==model)&(qs.period==period)&(qs.state==group)].iloc[0]
                assert abs(under+over-r.original+r.candidate)<1e-10
                rows.append(dict(asset=k,model=model,period=period,group=group,n=len(u),above=a.gt(0).sum(),
                    forced=forced.sum(),mse_gain_forced=gain[forced].sum()/len(u),mse_gain=gain.mean(),
                    under_gain=under,over_gain=over,pinball_gain=under+over))
    return rows
Path("r164").mkdir(exist_ok=True)
a=pd.DataFrame([r for k in ["BTCUSDT","ETHUSDT","SOLUSDT","BNBUSDT"] for r in calculate(k)])
write(a,"r164/sides.csv")
print(a.query("model=='C' and group=='weekend'").to_string(index=False))
print(a.query("model=='C' and group=='all' and period=='late'").to_string(index=False))

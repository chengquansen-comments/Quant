from vintage396 import vintages,np,pd,Path,write
from outside395 import assemble,limit
def concentration(d):
    r=pd.read_csv(".local/r393.csv",index_col=0,parse_dates=[0]).close
    v=np.log(r).diff()
    results=[]
    for t,g in d[d.end21>limit].iterrows():
        a=v.loc[t:g.end21].iloc[1:]
        assert len(a)==21 and abs(a.std()*np.sqrt(252)-g.future)<1e-12
        s=(a-a.mean()).pow(2)
        s=s/s.sum()
        i,j=pd.to_datetime(["2026-11-20","2026-11-23"])
        omit=a.abs().idxmax()
        both=i in a.index and j in a.index
        other=dict(max_share=s.max(),peak=s.idxmax().date(),friday=s.get(i,np.nan),monday=s.get(j,np.nan))
        for label,target in [("full",a),("omit_max",a.drop(omit)),("without_both",a.drop([i,j]) if both else None)]:
            if target is None:continue
            value=target.std()*np.sqrt(252)
            results.append(dict(anchor=t.date(),last=g.end21.date(),mode=label,both=both,touches_monday=j in a.index,
                sector=np.log(g.sector/value),realized=np.log(g.realized/value),tech=np.log(g.tech/value),**other))
    f=pd.DataFrame(results)
    rows=[]
    for tag,g in f.groupby("mode"):
        for periods,a in [("all",g),("both",g[g.both]),("no_mon",g[~g.touches_monday])]:
            if a.empty:continue
            rows.append(dict(mode=tag,slice=periods,n=len(a),avg_peak=a.max_share.mean(),avg_mon=a.monday.mean(),
                avg_fri=a.friday.mean(),ratio=np.exp(a.sector.median()),mse=a.sector.pow(2).mean(),
                gain=1-a.sector.pow(2).sum()/a.realized.pow(2).sum(),mae_gain=1-a.sector.abs().sum()/a.realized.abs().sum()))
    write(f[f["mode"]=="full"][["anchor","last","max_share","peak","friday","monday"]],"r397/shares.csv")
    return pd.DataFrame(rows)
def returns():
    z=vintages()[-1][1]
    r={}
    for k in ["SOXS","SOXX","SMH"]:
        a=z[k]
        for key,v in [("full",a.close/a.close.shift()),("gap",a.open/a.close.shift()),("session",a.close/a.open)]:
            r[k+"_"+key]=np.log(v)
    x=pd.DataFrame(r).loc["2026-10-22":]
    for k in ["SOXS","SOXX","SMH"]:
        assert abs(x[k+"_full"]-x[k+"_gap"]-x[k+"_session"]).max()<1e-12
    rows=[]
    for scope,g in [("all",x),("both",x.loc[["2026-11-20","2026-11-23"]]),("without",x.drop(pd.to_datetime(["2026-11-20","2026-11-23"])))]:
        for tag in ["full","gap","session"]:
            a=g["SOXS_"+tag]
            for k in ["SOXX","SMH"]:
                b=g[k+"_"+tag]
                rows.append(dict(scope=scope,component=tag,asset=k,n=len(g),opposite=(a*b<0).sum(),mean_abs_log=a.abs().mean(),
                    corr=a.corr(b) if len(g)>2 else None,mean_abs_simple_residual=(np.expm1(a)+3*np.expm1(b)).abs().mean()))
    write(x.loc[["2026-11-20","2026-11-23"]].rename_axis("date").reset_index(),"r398/contrast.csv")
    return pd.DataFrame(rows)
if __name__=="__main__":
    for n in [397,398]:Path(f"r{n}").mkdir(exist_ok=True)
    b=concentration(assemble())
    a=returns()
    write(b,"r397/stress.csv")
    write(a,"r398/summary.csv")
    print(b.round(4).to_string(index=False))
    print(a[a.scope=="all"].round(4).to_string(index=False))

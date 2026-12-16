"""OIL-ATTRIBUTION 1.0. Partition refitting and current innovation effects analytically."""
from oil1181 import pd,np,out
from itertools import product
def decompose(v,asset,controls):
    small=["recent","prior","change1","change3","change12"]
    big=small+controls
    g=v.dropna(subset=big+["shock","hold","y"]).sort_values("origin")
    n=np.searchsorted(g.mature.array.asi8,g.origin.array.asi8,side="left")
    active=np.r_[0,g.shock.gt(0).cumsum()][n]
    at=np.where((n>=60)&(active>=5))[0]
    y=g.y.to_numpy()
    z=g.iloc[at][["origin","asset","h","window","mature","final","first","episode","rest","source","change3","shock","y","hold"]].copy()
    z["n_train"]=n[at];z["last"]=g.mature.iloc[n[at]-1].values
    z["U"]=[y[:n[i]].mean() for i in at]
    assert (z["last"]<z.origin).all()
    for label,base in [("S",small),("C",big)]:
        X=g[base+["shock"]].to_numpy()
        rows=[]
        for i in at:
            q=n[i];raw=X[:q];mu=raw.mean(axis=0);sd=raw.std(axis=0);sd[sd<1e-12]=1
            test=(X[i]-mu)/sd
            design=(raw-mu)/sd
            a=design[:,:-1];feature=design[:,-1]
            gram=a.T@a+4*np.eye(a.shape[1])
            mean=y[:q].mean();center=y[:q]-mean
            fullbeta=np.linalg.solve(design.T@design+4*np.eye(design.shape[1]),design.T@center)
            basepred=mean+test[:-1]@np.linalg.solve(gram,a.T@center)
            final=mean+test@fullbeta
            implied=mu[-1]+sd[-1]*test[:-1]@np.linalg.solve(gram,a.T@feature)
            beta=fullbeta[-1]/sd[-1]
            direct=beta*X[i,-1];refit=-beta*implied
            assert abs(basepred+direct+refit-final)<1e-8
            impact=2*y[i]-basepred-final
            contrib=impact*direct
            balance=impact*refit
            assert abs(contrib+balance-((y[i]-basepred)**2-(y[i]-final)**2))<1e-7
            rows.append([basepred,final,beta,implied,direct,refit,contrib,balance])
        z[[label+tag for tag in ["","x","_coef","_implicit","_direct","_refit","_contribution","_balance"]]]=np.array(rows)
    z["kind"]=np.select([z["first"],z.shock.gt(0),z.change3.gt(0)],["entry","continuing","rise"],default="other")
    z["separate"]=False
    last=-1
    for i,r in z.iterrows():
        if r.origin.ordinal>=last:
            z.loc[i,"separate"]=True;last=r.final.ordinal
    return z
def parts(z):
    rows=[]
    for (asset,h,window),g in z.groupby(["asset","h","window"]):
        for sample,a in [("full",g),("no_crisis",g[(g.origin.dt.year>2021)|(g.mature.dt.year<2020)])]:
            for lab in ["S","C"]:
                total=((a.y-a[lab])**2).sum()
                for tag,v in [("all",a)]+list(a.groupby("kind"))+[(str(year),w) for year,w in a.groupby(a.origin.dt.year)]:
                    direct=v[lab+"_contribution"].sum();rest=v[lab+"_balance"].sum()
                    rows.append(dict(asset=asset,h=h,window=window,sample=sample,model=lab,group=tag,n=len(v),
                        total=total,direct=direct/total,refit=rest/total,overall=(direct+rest)/total))
    return pd.DataFrame(rows)
def run():
    f=pd.read_csv("r1177/inputs.csv").query("mode=='real' and window==36")
    d=f.merge(pd.read_csv("r1179/labels.csv"),on="origin")
    for col in ["origin","mature","final"]:d[col]=pd.PeriodIndex(d[col],freq="M")
    x=pd.concat([decompose(g,k,[i for i in "IPMC" if i!=k]+["spread","slope","rms"]) for (k,h),g in d.groupby(["asset","h"])],ignore_index=True)
    earlier=pd.read_csv("r1180/paths.csv.gz").query("mode=='real' and window==36")
    earlier.origin=pd.PeriodIndex(earlier.origin,freq="M")
    a=x.merge(earlier,on=["origin","asset","h"],suffixes=("","_old"),validate="one_to_one")
    assert len(a)==len(earlier)==len(x)
    assert max(abs(a[k]-a[k+"_old"]).max() for k in ["C","Cx","S","Sx","U","y"])<1e-7
    out(x,"r1184/reconstruction.csv")
    out(parts(x),"r1185/attribution.csv")
    print(len(a))
if __name__=="__main__":run()

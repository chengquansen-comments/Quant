"""CREDIT-BASE-CLOCK 1.0. Differences are conditional projections on the same label."""
from hazard987 import pd,np,out,ridge,cols,score,group
from turn422 import rolling
def data():
    x=pd.read_csv("r982/origins.csv").query("sector=='HH' and band==0")
    orig=x[x.lag==2].set_index("origin")
    early=x[x.lag==1].set_index("origin")[["C","Cphase"]].add_prefix("fast")
    f=pd.read_csv("r742/flows.csv").query("sector=='HH'")
    g=f[f.k=="I"].set_index("q")
    c=f[f.k=="C"].set_index("q")
    a=orig.join(early).join(g[["previous","enter"]].rename(columns={"previous":"base1","enter":"base2"}))
    a=a.join(c[["enter","leave"]])
    assert abs(a.C-a.enter+a.leave).max()<1e-8
    for k in ["base1","base2","C","Cphase","fastC","fastCphase","enter","leave"]:
        a[k+"_x"]=a[k]*a.Iphase
    diag=[]
    for q,r in a.iterrows():
        t=pd.Period(q,freq="Q")
        mean=(r.base1+r.base2)*.5
        for h,base in [(1,r.base1),(2,r.base2)]:
            check=str(t+h+2)
            if check not in g.index:continue
            new=g.loc[check]
            assert pd.Period(new.end,freq="Q")==t+h
            assert abs((new.enter-mean)+(mean-base)+(base-new.leave)-new.annual_move)<1e-8
            def sign(v):return int(np.sign(round(v,9)))
            diag.append(dict(origin=q,h=h,target=new.end,label_vintage=check,base=base,revised_base=new.leave,phase=r.Iphase,
                 mean=mean,entrant=new.enter-mean,exit_effect=mean-base,revision=base-new.leave,net=new.annual_move,
                 enter_sign=sign(new.enter-mean),base_sign=sign(mean-base),sign=sign(new.annual_move),
                 revision_flip=sign(new.enter-base)!=sign(new.annual_move)))
    d=pd.DataFrame(diag)
    out(a.reset_index(),"r993/known.csv")
    out(d,"r993/decomposition.csv")
    out(d.groupby(["h","phase","enter_sign","base_sign","sign","revision_flip"]).size().rename("n").reset_index(),"r994/counts.csv")
    y=pd.read_csv("r983/labels.csv").query("sector=='HH' and band==0 and lag==2 and target=='I' and mode=='early'")
    v=y.join(a.drop(columns=["sector","band","lag"]),on="origin",validate="many_to_one")
    for k in ["origin","mature"]:v[k]=pd.PeriodIndex(v[k],freq="Q")
    return v
def expand(*k):return list(k)+[t+"_x" for t in k]
def run():
    x=data()
    ref=pd.read_csv("r984/origins.csv.gz").query("sector=='HH' and lag==2 and band==0 and source=='C' and target=='I' and mode=='early'")
    paths=[];audit=[];stats=[]
    for h,v in x.groupby("h"):
        v=v.set_index("origin").sort_index()
        for model,base,extra,pair in [
            ("original",False,expand("C","Cphase"),False),
            ("net",True,expand("C","Cphase"),False),
            ("new",True,expand("enter"),False),
            ("exit",True,expand("leave"),False),
            ("split",True,expand("enter","leave"),False),
            ("paired2",True,expand("C","Cphase"),True),
            ("paired1",True,expand("fastC","fastCphase"),True)]:
            s=cols("I")+(expand("base1","base2") if base else [])
            c=s+cols("P")+cols("M")
            f=v.dropna(subset=["fastC","fastCphase"]) if pair else v
            t=rolling(f,s,c,extra,24,True)
            for col in ["phase","report","lead","economic"]:
                t[col]=f.loc[t.origin,col].values
            t["model"]=model;t["h"]=h
            if model=="original":
                u=ref[ref.h==h]
                assert list(u.origin)==list(t.origin.astype(str))
                for m in ["S","C","Sx","Cx","y","U","n_train"]:
                    assert abs(t[m].values-u[m].values).max()<1e-8
            info,counts=score(t,("HH",2,0,"I",h,"early","C"))
            stats.append(dict(model=model,**info))
            for item in counts:
                item["variant"]=model;audit.append(item)
            paths.append(t)
    z=pd.concat(paths,ignore_index=True)
    out(z,"r995/paths.csv")
    out(pd.DataFrame(stats),"r995/metrics.csv")
    out(pd.DataFrame(audit),"r996/alerts.csv")
    info=[]
    for scope,rows in [("all",z),("no_fast",z[~z.model.str.startswith("paired")]),("paired",z[z.model.str.startswith("paired")])]:
        sets=[set(v.origin) for _,v in rows.groupby(["model","h"])]
        common=set.intersection(*sets)
        for (m,h),v in rows.groupby(["model","h"]):
            u=v[v.origin.isin(common)]
            assert len(common)==len(u)>0
            loss=u[["S","C","Sx","Cx","U"]].sub(u.y,axis=0).pow(2).mean()
            pos=u[u.y==1]
            info.append(dict(scope=scope,model=m,h=h,n=len(u),first=u.origin.min(),end=u.origin.max(),events=pos.report.nunique(),
                hits=pos[pos.Cx>.5].report.nunique(),fp=sum((u.y==0)&(u.Cx>.5)),S_gain=1-loss.Sx/loss.S,C_gain=1-loss.Cx/loss.C,**loss.to_dict()))
    out(pd.DataFrame(info),"r996/common.csv")
    dif=[]
    for h,v in z.groupby("h"):
        a=v[v.model=="paired1"].set_index("origin")
        b=v[v.model=="paired2"].set_index("origin")
        assert a.index.equals(b.index)
        assert (a[["S","C","y","n_train","last"]]==b[["S","C","y","n_train","last"]]).all().all()
        for ref in ["S","C"]:
            x=(a[ref+"x"]-a.y)**2;y=(b[ref+"x"]-b.y)**2
            dif.append(dict(h=h,control=ref,n=len(a),fast=x.mean(),slow=y.mean(),improvement=1-x.sum()/y.sum(),
                        better=sum(x<y),worse=sum(x>y)))
    out(pd.DataFrame(dif),"r997/timing.csv")
    print(len(z))
if __name__=="__main__":run()

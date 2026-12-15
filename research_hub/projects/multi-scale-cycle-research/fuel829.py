"""Real-time gasoline panel. Each model uses identical rows within each horizon."""
from turn422 import pd,np,out,rolling,ridge,corr
from fx727 import frame
def forecast(x,series,lead):
    s=[series]
    c=s+[series+"3","core" if series=="headline" else "headline","oil","sine","cosine","PPC","PRC"]
    add=["gas"]
    a=x.assign(y=x[series+"_label"].shift(-lead-1),mature=x.index+lead+1)
    a=a.dropna(subset=c+add+["y"])
    z=rolling(a,s,c,add,60,False)
    assert z.origin.is_unique and (z["last"]<z.origin).all() and (z.origin+lead+1==z.mature).all()
    z["zero"]=0.
    z["hold"]=a[series].loc[z.origin].values
    z["gas"]=a.gas.loc[z.origin].values
    w=[]
    for t in z.itertuples():
        tr=a[a.mature<t.origin]
        assert len(tr)==t.n_train
        w.append(ridge(tr[add].values,tr.y.values,a.loc[t.origin,add].values.astype(float)))
    z["solo"]=w
    z["series"]=series;z["lead"]=lead
    return z
def analysis(z):
    key=z.series.iloc[0]+"-"+str(z.lead.iloc[0])
    rows=[];diag=[]
    years=z.origin.dt.year
    enough=len(z)>=120 and years.nunique()>=10
    def omit(y,j=0):return (years>y+j)|(z.mature.dt.year<y)
    for name in ["augmented","solo"]:
        ok=True
        summary={}
        for p in [2,1]:
            loss=z[["U","zero","hold","S","C","Sx","Cx","solo"]].sub(z.y,axis=0).abs().pow(p)
            for b in ["S","C"]:
                ext=b+"x" if name=="augmented" else "solo"
                delta=loss[b]-loss[ext]
                def gain(mask):
                    a=loss.loc[mask,b].sum()
                    return delta[mask].sum()/a if a else np.nan
                end=[i for i in range(11,len(z)) if z.origin.iloc[i-11]+11==z.origin.iloc[i]]
                sums=delta.rolling(12).sum().values
                _,i,j=max((sums[i]+sums[j],i,j) for i in end for j in end if j>=i+12)
                keep=np.ones(len(z),dtype=bool)
                keep[i-11:i+1]=False;keep[j-11:j+1]=False
                effects=dict(trim=gain(~z.index.isin(delta.nlargest(2).index)),year=min(gain(omit(y)) for y in range(years.min(),z.mature.dt.year.max()+1)),
                     blocks=gain(keep),ex08=gain(omit(2008,1)),ex20=gain(omit(2020,1)),both=gain(omit(2008,1)&omit(2020,1)),
                     later=gain(z.origin>=pd.Period("2018-07")))
                score=delta.sum()/loss[b].sum()
                controls=["U","zero","hold"]+(["solo"] if name=="augmented" else [])
                ok &= (score>=.01 if p==2 else score>0) and min(effects.values())>0 and all(loss[ext].mean()<loss[u].mean() for u in controls)
                summary[b+("_gain" if p==2 else "_mae")]=score
                diag.append(dict(key=key,mode=name,loss=p,baseline=b,n=len(z),first=z.origin.min(),last=z.origin.max(),
                      peak=z.origin.iloc[delta.argmax()],net=delta.sum(),top=delta.max(),end1=z.origin.iloc[i],end2=z.origin.iloc[j],
                      extreme=gain(~z.index.isin(z.gas.abs().nlargest(3).index)),**effects))
            for k,v in loss.mean().items():summary[k if p==2 else k+"_abs"]=v
        rows.append(dict(id=key+"-"+name,asset=z.series.iloc[0],n=len(z),years=years.nunique(),skill=summary["C_gain"],
                     pass_screen=bool(enough and ok),outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",**summary))
    return rows,diag
def run():
    x=frame("r824/inputs.csv")
    all_diag=[];panels={};pairs=[];sensitivity=[]
    for i,tasks in [(825,[("headline",0)]),(826,[("headline",1)]),(827,[("core",0),("core",1)])]:
        records=[];predictions=[]
        for k,h in tasks:
            z=forecast(x,k,h)
            panels[k,h]=z.set_index("origin")
            rows,u=analysis(z)
            records+=rows;all_diag+=u;predictions.append(z)
        f=pd.DataFrame(records)
        print(i,f[["id","n","S_gain","C_gain","C_mae","solo","Cx","U","outcome"]].round(4).to_string(index=False),flush=True)
        out(f,f"r{i}/scores.csv")
        out(pd.concat(predictions,ignore_index=True),f"r{i}/predictions.csv")
    common=sorted(set.intersection(*(set(v.index) for v in panels.values())))
    for (k,h),g in panels.items():
        z=g.loc[common]
        for tag,v in [("all",z),("old",z.loc[:"2018-04"]),("later",z.loc["2018-07":])]:
            m=v[["U","S","C","Sx","Cx","solo","hold","zero"]].sub(v.y,axis=0).pow(2).mean()
            pairs.append(dict(k=k,h=h,period=tag,n=len(v),**m.to_dict(),direct=1-m.solo/m.U,extra=1-m.Cx/m.C))
        w=x.loc[common,["gas","oil","PRC","PPC",k]].copy()
        w["y"]=z.y
        d=w[["gas","y","oil","PRC","PPC",k]].round(8)
        sensitivity.append(dict(k=k,h=h,n=len(d),raw=corr(d,0),controlled=corr(d,1),
            up=(z.gas>0).sum(),down=(z.gas<0).sum(),vol=z.y.std(),same=(z.y*z.gas>0).sum()))
    out(pd.DataFrame(all_diag),"r828/stability.csv")
    out(pd.DataFrame(pairs),"r828/common.csv")
    out(pd.DataFrame(sensitivity),"r829/conditional.csv")
if __name__=="__main__":run()

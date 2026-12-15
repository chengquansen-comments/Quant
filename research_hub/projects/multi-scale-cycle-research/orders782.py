"""US-MBOS 1.0. Preserve official release and ex-post re-seasonalized results separately."""
from revisions778 import inputs,features,measures,pd,np,out
from turn422 import rolling,metrics,valid
from long436 import assets
from fx722 import clock
def score(x,s,c,add,k,edition):
    x=x[x.mature<=clock[-1]].dropna(subset=["hold"])
    z=rolling(x,s,c,add,72,False)
    assert (z["last"]<z.origin).all()
    z["hold"]=x.hold.loc[z.origin].values
    z["edition"]=edition
    z["key"]=k
    stats={};summary=[];ok=True
    for power in [2,1]:
        m=metrics(z,power)
        m["hold"]=z.y.sub(z.hold).abs().pow(power).mean()
        ok &= valid(m) and max(m["Sx"],m["Cx"])<m["hold"]
        if power==2:ok &= min(m["S_gain"],m["C_gain"])>=.01
        for b in ["S","C"]:
            base=z.y.sub(z[b]).abs().pow(power)
            diff=base-z.y.sub(z[b+"x"]).abs().pow(power)
            arr=diff.rolling(12).sum().values
            # A complete year block cannot silently bridge a missing origin.
            ends=[j for j in range(11,len(z)) if z.origin.iloc[j-11]+11==z.origin.iloc[j]]
            _,i,j=max((arr[i]+arr[j],i,j) for i in ends for j in ends if j>=i+12)
            keep=np.ones(len(z),dtype=bool)
            keep[i-11:i+1]=False;keep[j-11:j+1]=False
            def omit(y):return (z.origin.dt.year>y+1)|(z.mature.dt.year<y)
            detail={}
            for name,p in [("ex08",omit(2008)),("both",omit(2008)&omit(2020)),("blocks",keep),
               ("after",z.origin>=pd.Period("2015-02")),*[("phase"+str(t),z.origin.array.asi8%3==t) for t in range(3)]]:
                detail[name]=diff[p].sum()/base[p].sum()
                ok &= detail[name]>0
            summary.append(dict(k=k,edition=edition,power=power,base=b,net=diff.sum(),total=base.sum(),
                peak=z.origin.at[diff.idxmax()],largest=diff.max(),peak2=z.origin.at[diff.nlargest(2).index[1]],
                two=diff.nlargest(2).sum(),first=z.origin.iloc[i],second=z.origin.iloc[j],**detail))
        if power==2:stats.update(m)
        else:stats.update({"mae_"+name:v for name,v in m.items() if name not in ["first","final","years"]})
    enough=len(z)>=120 and stats["years"]>=10
    return dict(id=k,asset=k,n=len(z),skill=stats["C_gain"],pass_screen=bool(enough and ok and edition=="first"),
          outcome="DIAGNOSTIC" if edition!="first" else "BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",
          **stats),z,summary
def run():
    start,rev,_,_=inputs()
    for k in rev.columns:
        rev[k]=rev[k].where(start.status=="OK")
    r=assets()
    original={};updates=[];changes=[];diags=[]
    for edition,d in [("first",start),("latest",rev)]:
        x=features(d)
        for i,keys in [(779,measures),(780,["market","Chips","Banks","Oil","Gold"])]:
            rows=[];forecasts=[]
            for k in keys:
                add=["gap","delivery","received"]
                f=x.assign(mature=x.index+5)
                if i==779:
                    s=[k,k+"_prior"]
                    c=measures+[u+"_prior" for u in measures]+["slope","spread"]
                    f["y"]=x[k].shift(-5)
                    f["hold"]=x[k]
                    if k=="ip":add=["gap","backlog","delivery"]
                    if k=="infl":add=["cost","received","delivery"]
                else:
                    v=r[k].rolling(3).sum()*100
                    f["past"]=v.shift()
                    f["ret"]=r.market.rolling(12).sum().shift()*100
                    f["risk"]=np.sqrt(r.market.pow(2).rolling(12).mean()).shift()*100
                    f["y"]=v.shift(-3)
                    f["hold"]=0.
                    s=["past"]
                    c=s+["ret","risk"]+measures+["slope","spread"]
                row,z,stats=score(f,s,c,add,k,edition)
                rows.append(row);forecasts.append(z);diags+=stats
                if edition=="first":original[k]=(row,z)
                else:
                    old,v=original[k]
                    assert z[["origin","mature","last","y","U","S","C"]].equals(v[["origin","mature","last","y","U","S","C"]])
                    updates.append(row)
                    for b in ["S","C"]:
                        changes.append(dict(k=k,b=b,n=len(z),first=old[b+"_gain"],final=row[b+"_gain"],
                             delta=row[b+"_gain"]-old[b+"_gain"],direction_flips=((v[b+"x"]*z[b+"x"])<0).sum(),
                             mean_abs=(v[b+"x"]-z[b+"x"]).abs().mean()))
            table=pd.DataFrame(rows)
            print(i,edition,table[["id","n","S_gain","C_gain","S_ex","C_ex","outcome"]].round(4).to_string(index=False),flush=True)
            if edition=="first":
                out(table,f"r{i}/scores.csv")
                out(pd.concat(forecasts,ignore_index=True),f"r{i}/predictions.csv")
    out(pd.DataFrame(updates),"r781/revised.csv")
    out(pd.DataFrame(changes),"r781/compare.csv")
    out(pd.DataFrame(diags),"r782/stability.csv")
if __name__=="__main__":run()

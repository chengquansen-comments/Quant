"""US-INVENTORY-LEVEL 1.0. Match all eligibility rows in the two measurement variants."""
from sales905 import pd,np,frame,months,out,axes
from turn422 import rolling,metrics,valid
from long436 import assets
def clock():
    m=axes+["business"]
    f=frame("r860/panel.csv")[m+["slope","money"]]
    f=f.join(f[m].shift(3).add_suffix("_prior"))
    d=frame("r903/compared.csv")
    return f.join(d[["inventory","ratio","direct","sales","computed"]]).reindex(months+1)
def compare(x,k):
    m=axes+["business"]
    s=[k,k+"_prior"]
    c=m+[j+"_prior" for j in m]+["slope","money"]
    a=x.assign(y=x[k].shift(-5),mature=x.index+5)
    a=a.dropna(subset=c+["inventory","direct","ratio","y"])
    result=[];pred=[];extra=[]
    for label in ["ratio","direct"]:
        z=rolling(a,s,c,["inventory",label],84,False)
        assert (z["last"]<z.origin).all()
        z["hold"]=a[k].loc[z.origin].values
        r={};ok=True
        for p in [2,1]:
            v=metrics(z,p)
            v["hold"]=z.y.sub(z.hold).abs().pow(p).mean()
            ok &= valid(v) and max(v["Sx"],v["Cx"])<v["hold"]
            if p==2:ok &= min(v["S_gain"],v["C_gain"])>=.01
            for b in ["S","C"]:
                base=(z.y-z[b]).abs().pow(p)
                diff=base-(z.y-z[b+"x"]).abs().pow(p)
                ends=[j for j in range(11,len(z)) if z.origin.iloc[j-11]+11==z.origin.iloc[j]]
                agg=diff.rolling(12).sum().values
                choices=[(agg[i]+agg[j],i,j) for i in ends for j in ends if j>=i+12]
                keep=np.ones(len(z),dtype=bool)
                if choices:
                    _,i,j=max(choices);keep[i-11:i+1]=False;keep[j-11:j+1]=False
                else:ok=False
                def omit(y):return (z.origin.dt.year>y+1)|(z.mature.dt.year<y)
                tests={}
                for name,mask in [("blocks",keep),("ex08",omit(2008)),("ex",omit(2008)&omit(2020)),
                                  ("pub",z.origin>=pd.Period("2015-02")),*[("phase"+str(j),z.origin.array.asi8%3==j) for j in range(3)]]:
                    tests[name]=diff[mask].sum()/base[mask].sum()
                    ok &= tests[name]>0
                extra.append(dict(k=k,basis=label,base=b,power=p,n=len(z),**tests))
            if p==2:r.update(v)
            else:r.update({"mae_"+j:num for j,num in v.items() if j not in ["first","final","years"]})
        enough=len(z)>=120 and r["years"]>=10
        result.append(dict(id=k+"-"+label,asset=k,n=len(z),skill=r["C_gain"],pass_screen=bool(ok and enough),
             outcome="BLOCKED" if not enough else "EXPLORATORY" if ok else "REJECTED",**r))
        pred.append(z.assign(id=k+"-"+label))
    cols=["origin","mature","last","n_train","S","C","y","U"]
    assert pred[0][cols].equals(pred[1][cols])
    return result,pred,extra
def markets(x):
    rows=[];monthly=[]
    z=x.dropna(subset=["inventory","direct"])
    z=z[z.index+5<=pd.Period("2026-11")]
    r=assets()
    for k in ["market","Chips","Banks","Oil","Gold"]:
        a=r[k].rolling(3).sum()*100
        d=z.assign(y=a.shift(-3),past=a.shift())
        old=pd.read_csv("r899/predictions.csv").query("id==@k").set_index("origin")
        old.index=pd.PeriodIndex(old.index,freq="M")
        d=d.loc[d.index.intersection(old.index)]
        assert np.allclose(d.y,old.y.loc[d.index],rtol=0,atol=1.e-8)
        for (stock,sale),g in d.groupby([np.sign(d.inventory),np.sign(d.direct)]):
            ig=g.index.asi8
            starts=1+np.sum(np.diff(ig)>1)
            keep=[]
            for t in g.index:
                if not keep or keep[-1]+3<=t:keep.append(t)
            rows.append(dict(asset=k,inventory=stock,sales=sale,n=len(g),years=g.index.year.nunique(),segments=starts,disjoint=len(keep),
                     up=g.y.gt(0).sum(),median=g.y.median(),mean=g.y.mean(),trim=g.y.drop(g.y.nlargest(2).index).mean(),past=g.past.mean()))
        monthly.append(d[["inventory","direct","ratio","y"]].reset_index(names="t").assign(k=k))
    out(pd.DataFrame(rows),"r907/assets.csv")
    out(pd.concat(monthly,ignore_index=True),"r907/origins.csv")
def run():
    x=clock()
    rows=[];pred=[];stress=[]
    for k in ["ip","infl","business","c"]:
        r,v,d=compare(x,k);rows+=r;pred+=v;stress+=d
    d=pd.DataFrame(rows)
    print(d[["id","n","first","S_gain","C_gain","outcome"]].round(4).to_string(index=False))
    out(d,"r906/scores.csv")
    out(pd.concat(pred,ignore_index=True),"r906/predictions.csv")
    markets(x)
    out(pd.DataFrame(stress),"r908/sensitivity.csv")
if __name__=="__main__":run()

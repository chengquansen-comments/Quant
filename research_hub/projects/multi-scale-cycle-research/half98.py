from sip67 import prepare,source,pd,np,Path,write,json
from signals21 import cboe,lock,frame
from validate30 import paired,ridge
def inputs():
    d,h,o,c,a,info=prepare()
    assert info==json.loads(Path("r66/checks.json").read_bytes())
    x=np.log(c).diff(axis=1)
    x[0]=np.log(c[0]/o[0])
    rv=x.pow(2).sum(axis=1,min_count=26).pow(.5).where(a.full)
    b,_=source()
    low=b.groupby("day").l.min().reindex(d.index)
    f,_=frame("SOXS",rv,np.log(h.max(axis=1)/low).where(a.full))
    f=f.reindex(d.index)
    v=cboe()
    lock(v,"r21/input.json")
    f["vix"]=np.log(v.VIX)
    f["vxn"]=np.log(v.VXN)
    high=h[[0,1]].max(axis=1,skipna=False)
    f["opening"]=np.log(high/o[0]).shift(-1)
    f["overnight"]=np.log(o[0].shift(-1)/d.close)
    f["total"]=np.log(high.shift(-1)/d.close)
    f["end"]=d.index.to_series().shift(-1)
    f=f.drop(columns=["y","fast"]).dropna()
    assert np.allclose(f.opening+f.overnight,f.total,atol=1e-13)
    assert (f.opening>=0).all()
    return f
def forecast(f,k,first="2017",stop="2023"):
    s=["x","v"]
    c=s+["t","dd","down","ew","control"]
    out=[]
    f=f.assign(y=f[k])
    for q,g in f[(f.end<stop)&(f.index>=first)].groupby(lambda t:t.to_period("Q")):
        tr=f[f.end<q.start_time]
        if len(tr)<500:
            continue
        z=g[["y","end"]].copy()
        z["zero"]=0.
        z["U"]=tr.y.mean()
        for key,cols in [("S",s),("Splus",s+["vxn"]),("C",c),("Cplus",c+["vxn"]),("broad",c+["vix"])]:
            z[key]=ridge(tr,g,cols)
        out.append(z)
    return pd.concat(out)
def evaluate(k,z):
    a=z.drop(columns=["y","end"]).sub(z.y,axis=0).pow(2)
    yr=a.groupby(a.index.year).sum()
    out=dict(id=k,asset="SOXS",n=len(a),**a.mean().to_dict())
    good=len(yr)>=3
    trim=a.drop(z.y.abs().nlargest(3).index)
    for b in ["C","S"]:
        x=b+"plus"
        gain=1-a[x].sum()/a[b].sum()
        annual=1-yr[x]/yr[b]
        omit=(1-(a[x].sum()-yr[x])/(a[b].sum()-yr[b])).min()
        q=paired(a[b],a[x])
        extreme=1-trim[x].sum()/trim[b].sum()
        good=good and gain>=.01 and a[x].sum()<min(a.zero.sum(),a.U.sum()) and (annual>0).mean()>.5 and min(omit,extreme,q["omit2"])>0
        out.update({b+"_gain":gain,b+"_minyear":omit,b+"_omit2":q["omit2"],b+"_extreme":extreme})
        out.update({b+str(i):v for i,v in annual.items()})
    out.update(skill=out["C_gain"],pass_screen=bool(good and out["Cplus"]<out["broad"]))
    return out
if __name__=="__main__":
    for k in ["r97","r98"]:
        Path(k).mkdir(exist_ok=True)
    f=inputs()
    g=f[f.end<"2023"]
    audit=[]
    for k in ["opening","overnight","total"]:
        v=g[k]
        audit.append(dict(field=k,n=len(v),zeros=int(v.eq(0).sum()),sd=v.std(),corr_total=v.corr(g.total),
            variance_contribution=v.cov(g.total)/g.total.var(),top3_share=v.pow(2).nlargest(3).sum()/v.pow(2).sum(),
            largest_date=g.end.loc[v.abs().idxmax()].date()))
    write(pd.DataFrame(audit),"r97/targets.csv")
    rows=[]
    for k in ["opening","total"]:
        z=forecast(f,k)
        z.to_csv(".local/r98-"+k+".csv",lineterminator="\n")
        rows.append(evaluate(k,z))
    b=pd.DataFrame(rows)
    write(b,"r98/scores.csv")
    print(pd.DataFrame(audit).to_string(index=False))
    print(b[["id","n","C_gain","S_gain","C_minyear","C_omit2","C_extreme","pass_screen"]].to_string(index=False))

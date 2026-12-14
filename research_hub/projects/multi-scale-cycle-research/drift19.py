"""Historical decomposition. Never create prospective predictions from a replay."""
from direct import direct, panel, pd, np
from screen import fit
y,_=direct()
rows=[]
for name,folder in [("SOXX","r04"),("SMH","r04"),("SOXS","r08")]:
    a=pd.read_csv(f".local/{folder}-{name}.csv",parse_dates=["day","end"],index_col="day")
    df,_=panel("inverse" if name=="SOXS" else name,a.y.reindex(y.index).fillna(0))
    if name=="SOXS":
        df["y"]=y
    df=df.dropna()
    for q,g in a.groupby(a.index.to_period("Q")):
        train=df[df.end<q.start_time]
        test=df.loc[g.index]
        assert test.y.equals(g.y)
        lim=train.v.quantile(.75)
        hi=test.v>=lim
        f=(train.v>=lim).mean()
        for model,cols in [("Down",["down"]),("B",["t","dd","v","down","ew"])]:
            p=fit(train[cols].values,train.y.values,test[cols].values)
            assert np.allclose(p,g[model],atol=1e-8,rtol=0)
            e=g.y-p
            delta=e[hi].mean()-e[~hi].mean()
            mix=(hi.mean()-f)*delta
            standardized=f*e[hi].mean()+(1-f)*e[~hi].mean()
            if hi.nunique()==2:
                assert abs(mix+standardized-e.mean())<1e-12
            rows.append(dict(asset=name,quarter=str(q),model=model,n=len(g),high=hi.sum(),
                high_training=f,bias=e.mean(),high_bias=e[hi].mean(),low_bias=e[~hi].mean(),
                mix=mix,standardized=standardized))
z=pd.DataFrame(rows)
z.to_csv("r19/drift.csv",index=False,lineterminator="\n",float_format="%.10g")
print("missing",z.mix.isna().sum())
for k,g in z[z.quarter.str.startswith("2026")].groupby(["asset","model"]):
    s=g.dropna()
    print(k,len(s),s.n.sum(),np.average(s[["bias","mix","standardized"]],weights=s.n,axis=0) if len(s) else "-")

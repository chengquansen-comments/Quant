from morning101 import inputs,B,fit,Path,pd,np,write
from update109 import nll
from screen import prices
f=inputs()
calendar=prices["SOXS"].index.to_series().diff().dt.days
f["P"]=np.log((1.15-.05*calendar/365)/1.00036)-f.g
f["Z"]=f.P/(f.v*np.sqrt(5))
f=f.dropna(subset=B+["g","risk","end_risk","abs_g","range_day","x","activity","P","Z"])
z=pd.read_csv(".local/r102.csv",index_col="day",parse_dates=["day"])
assert len(z)==950
for q,g in z.groupby(z.index.to_period("Q")):
    tr=f[f.end_risk<q.start_time]
    assert g.n_train.eq(len(tr)).all()
    for key,cols in [("P",["P"]),("PZ",["P","Z"]),("gap",["g"]),("DG",["down","g"]),("BG",B+["g"])]:
        p=fit(tr[cols].values,tr.risk.values,f.loc[g.index,cols].values)
        if key in g and key not in ("P","PZ"):
            assert np.allclose(g[key],p,atol=1e-11,rtol=0)
        z.loc[g.index,key]=p
rows=[]
for year,g in [("all",z),*z.groupby(z.index.year)]:
    row=dict(year=year,n=len(g),max_P_vs_gap=(g.P-g.gap).abs().max())
    a=g[["gap","P","PZ","DG","BG"]].sub(g.y,axis=0).pow(2).mean()
    row.update(a.to_dict())
    for k in ("DG","BG"):
        row["PZ_vs_"+k]=1-a.PZ/a[k]
        row["nll_PZ_vs_"+k]=1-nll(g.PZ,g.y)/nll(g[k],g.y)
    rows.append(row)
Path("r127").mkdir(exist_ok=True)
a=pd.DataFrame(rows)
write(a,"r127/controls.csv")
print(a.to_string(index=False))

from opening29 import bars,touch,pd,np,Path,write
d=bars()
q=touch(d,.05)
z=pd.read_csv(".local/r70.csv",parse_dates=["day"],index_col="day")
slots=d.index.get_indexer(z.index)
j=q.loc[z.index,"first"].values
assert (z.y.values==(j>0)).all()
hit=pd.Series(slots+j,index=z.index).where(j>0)
labels=np.unique(hit.dropna())
cluster=pd.Series(np.cumsum(np.r_[True,np.diff(labels)>5]),index=labels)
group=hit.map(cluster)
loss=z[["U","B","Down","control","X"]].sub(z.y,axis=0).pow(2)
rows=[]
def measure(key,weights):
    b=loss.mul(weights,axis=0).sum()/weights.sum()
    rows.append(dict(scheme=key,n=int((weights>0).sum()),positive_weight=weights[z.y==1].sum(),
        **b.to_dict(),skill=1-b.X/b.B,vs_down=1-b.X/b.Down,vs_control=1-b.X/b.control))
measure("all",pd.Series(1.,index=z.index))
for key,v in [("hit_day",hit),("episode",group)]:
    w=1/v.groupby(v).transform("size")
    w=(w*z.y.sum()/w.sum()).fillna(1)
    assert abs(w.sum()-len(z))<1e-9
    measure(key,w)
for j in range(5):
    measure("phase"+str(j),pd.Series((slots-slots[0])%5==j,index=z.index).astype(float))
out=pd.DataFrame(rows)
Path("r79").mkdir(exist_ok=True)
write(out,"r79/weights.csv")
print(len(labels),group.nunique())
print(out[["scheme","n","positive_weight","skill","vs_down","vs_control"]].to_string(index=False))

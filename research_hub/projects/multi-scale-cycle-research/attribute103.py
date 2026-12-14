from opening29 import bars,touch,pd,np,Path,write
d=bars()
z=pd.read_csv(".local/r102.csv",index_col=0,parse_dates=[0])
first=touch(d,.05)
t=d.index.get_indexer(z.index)
q=first.reindex(d.index[t-1])
assert np.array_equal(q["first"].gt(0),z.y)
g=q["first"].values
z["part"]=np.select([g==0,z.open_hit.values,g==1],["no_touch","first_open","first_intraday"],default="later")
rows=[]
for b,x in [("B","BG"),("Down","DG")]:
    base=(z.y-z[b]).pow(2)
    new=(z.y-z[x]).pow(2)
    gain=base-new
    groups=[*z.groupby("part"),("no_first_day",z[(g!=1)]),("pre2026",z[z.index.year<2026]),
        *z.groupby(z.index.year),*[("phase"+str(i),z.iloc[i::5]) for i in range(5)]]
    for name,a in groups:
        ix=a.index
        rows.append(dict(base=b,group=name,n=len(ix),events=int(a.y.sum()),rate=a.y.mean(),mean_before=a[b].mean(),
            mean_after=a[x].mean(),loss_before=base[ix].mean(),loss_after=new[ix].mean(),
            change=gain[ix].sum(),share=gain[ix].sum()/gain.sum(),skill=1-new[ix].sum()/base[ix].sum()))
out=pd.DataFrame(rows)
Path("r103").mkdir(exist_ok=True)
write(out,"r103/contribution.csv")
print(out.query("base=='Down'")[["group","n","events","rate","mean_before","mean_after","share","skill"]].to_string(index=False))

from validate347 import pd,np,Path,write,block
def compare(z,tests=True):
    rows=[]
    for m in ["Sx","Cx"]:
        err=z[["A",m]].sub(z.y,axis=0).abs()
        a=err**2
        def skill(g):return 1-g[m].sum()/g.A.sum()
        d=a.A-a[m]
        sums=np.convolve(d,np.ones(28),"valid")
        j=np.argmax(np.maximum.accumulate(sums[:-28])+sums[28:])+28
        i=np.argmax(sums[:j-27])
        row=dict(candidate=m,n=len(z),mse=a[m].mean(),category=a.A.mean(),gain=skill(a),mae=skill(err),
            best=d.idxmax().date(),drop_best=skill(a.drop(d.idxmax())),omit2=skill(a.drop(a.index[np.r_[i:i+28,j:j+28]])),
            announced=skill(a[z.scheduled.eq(1)]),ordinary=skill(a[z.scheduled.eq(0)]))
        for yr,g in a.groupby(a.index.year):row[str(yr)]=skill(g)
        if tests:
            for l in [28,84]:row["adjusted_"+str(l)]=min(1,block(d.values,l)["raw"]*4)
        rows.append(row)
    return pd.DataFrame(rows)
def means(z):
    rows=[]
    for k in ["S","Sx","C","Cx","A"]:
        for i,g in z.groupby("scheduled"):
            rows.append(dict(model=k,scheduled=i,n=len(g),actual=g.y.mean(),predicted=g[k].mean(),
                mean_error=(g[k]-g.y).mean(),mse=(g[k]-g.y).pow(2).mean(),geometric_pct=100*np.exp(g[k].mean())))
    return pd.DataFrame(rows)
if __name__=="__main__":
    Path("r348").mkdir(exist_ok=True)
    z=pd.read_csv(".local/r347-RATIOUSDT.csv",parse_dates=[0],index_col=0)
    a=compare(z)
    b=means(z)
    write(a,"r348/versus_mean.csv")
    write(b,"r348/groups.csv")
    print(a.to_string(index=False))
    print(b[b.model.isin(["C","Cx","A"])].to_string(index=False))

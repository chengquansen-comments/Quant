from shape85 import prepare,walk,pd,np,Path,write
def separate(g):
    last=pd.Timestamp.min
    n=events=0
    for t,r in g.iterrows():
        if t>=last:
            last=r.end
            n+=1
            events+=r.y
    return n,int(events)
def one(k):
    f,cut,h=prepare(k)
    z=walk(f,"2024","2027")
    for q,g in z.groupby(z.index.to_period("Q")):
        tr=f[f.end<q.start_time].dropna()
        assert g.n_train.eq(len(tr)).all()
        v=f.loc[g.index,"v"]
        for key,a in [("long",tr),("local",tr.tail(365 if h==7 else 252))]:
            z.loc[g.index,key]=v.gt(a.v.quantile(.75)).astype(int)
    z["group"]=z.long*2+z.local
    z.to_csv(".local/r89-"+k+".csv",lineterminator="\n")
    counts=[]
    cells=[]
    for year,u in [("all",z),*z.groupby(z.index.year)]:
        row=dict(asset=k,year=year,n=len(u),changed=u.long.ne(u.local).sum())
        for col in ("long","local"):
            x=u[u[col]>0]
            n,events=separate(x)
            row.update({col+"_n":len(x),col+"_fraction":len(x)/len(u),col+"_separated":n,col+"_events":events})
        counts.append(row)
        for num,state in enumerate(["neither","only_local","only_long","both"]):
            g=u[u.group==num]
            n,events=separate(g)
            cells.append(dict(asset=k,year=year,group=state,n=len(g),events=int(g.y.sum()),separated=n,
                separated_events=events,B_bias=(g.y-g.B).mean(),Down_bias=(g.y-g.Down).mean()))
    return counts,cells
if __name__=="__main__":
    for folder in ("r88","r89"):
        Path(folder).mkdir(exist_ok=True)
    cnt=[]
    cel=[]
    for k in ["BTCUSDT","ETHUSDT","SMH","SOXS","SOXX"]:
        c,d=one(k)
        cnt+=c
        cel+=d
    a,b=pd.DataFrame(cnt),pd.DataFrame(cel)
    write(a,"r88/coverage.csv")
    write(b,"r89/bias.csv")
    print(a[a.year.eq("all")].to_string(index=False))
    print(b[b.year.eq("all")&b.group.eq("only_local")].to_string(index=False))

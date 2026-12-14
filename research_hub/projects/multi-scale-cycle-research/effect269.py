from joint265 import dataset,ridge,frozen,Path,write,pd,np
def effects():
    f=frozen()
    rows=[]
    support=[]
    for k in ["z","q"]:
        d,s,c,w=dataset(f,k,0)
        main=pd.read_csv(f".local/r267-{k}.csv",index_col=0,parse_dates=[0])
        lag=pd.read_csv(f".local/r267-{k}-lag.csv",index_col=0,parse_dates=[0])
        shared=main.index.intersection(lag.index)
        assert main.loc[shared,"y"].equals(lag.loc[shared,"y"])
        for label,x in [("original",main),("delayed",lag)]:
            g=x.loc[shared]
            for m in ("S","C"):
                for tag in ("full","weekend"):
                    support.append(dict(target=k,clock=label,model=m,version=tag,n=len(g),
                        gain=1-(g[m+tag]-g.y).pow(2).sum()/(g[m]-g.y).pow(2).sum()))
        for q,g in main.groupby(main.index.to_period("Q")):
            tr=d[d.end<q.start_time]
            same=d.loc[[g.index[0]]*7].copy()
            same[w]=np.eye(7)
            same["weekend"]=[0.,0.,0.,0.,0.,1.,1.]
            for tag,cols in [("full",w),("weekend",["weekend"])]:
                y=ridge(tr,same,c+cols)
                test=d.loc[g.index]
                assert abs(ridge(tr,test,c+cols)-g["C"+tag]).max()<1e-11
                for j,v in enumerate(y-y[:5].mean()):
                    rows.append(dict(target=k,variant=tag,quarter=str(q),weekday=j+1,unit_shift=v,
                        typical_ratio=np.exp(v) if k=="q" else None))
    return pd.DataFrame(rows),pd.DataFrame(support)
if __name__=="__main__":
    Path("r269").mkdir(exist_ok=True)
    a,b=effects()
    write(a,"r269/weekday.csv")
    write(b,"r269/common.csv")
    print(a.groupby(["target","variant","weekday"]).unit_shift.agg(["min","max"]).round(4))
    print(b[b.model=="C"].to_string(index=False))

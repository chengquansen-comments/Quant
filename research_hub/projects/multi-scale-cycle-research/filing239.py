from filing238 import data,run,measure,pd,Path,write
if __name__=="__main__":
    Path("r239").mkdir(exist_ok=True)
    t,f=data()
    out=[]
    checks=[]
    for k in ("risk","remaining"):
        z=run(f,k)
        z.to_csv(".local/r239-"+k+".csv",index_label="day")
        out.append(measure(z,k))
        for event,g in z.groupby("event"):
            losses=g[["S","C","Splus","Cplus"]].sub(g.y,axis=0).pow(2)
            checks.append(dict(target=k,event=event,n=len(g),avg=g.y.mean(),**losses.mean().to_dict()))
    a=pd.DataFrame(out)
    write(a,"r239/scores.csv")
    write(pd.DataFrame(checks),"r239/groups.csv")
    print(a.T.to_string())

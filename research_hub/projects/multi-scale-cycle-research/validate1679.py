"""EA-NEWS-ASSETS 1.1. Check independent market and survey clocks, including identical delays."""
from post1675 import pd,np,out,cache
from validate1534 import test
from update import put
ids=["schedule","day"]
exact=["origin","end","n_train"]
nums=["news","truth","U","hold","S","C","Sx","Cx"]
def run():
    x=pd.read_csv(cache/"predictions.csv.gz").query("source=='I' & asset=='BTCUSDT' & measure=='risk' & h==30").copy()
    for k in ["origin","end","mature","release"]:x[k]=pd.to_datetime(x[k],utc=True,format="mixed")
    x["year"]=pd.to_datetime(x.day).dt.year
    x["n_train"]=x.trained
    v=x[ids+exact+nums].copy()
    for k in ["origin","end"]:v[k]=v[k].dt.strftime("%Y-%m-%d")
    check=lambda k:v[v.schedule==k].set_index("day").drop(columns="schedule")
    assert check("day").equals(check("close"))
    out(v,"r1679/main.csv")
    stats=[];tests=[]
    for k,g in x.groupby("schedule"):
        i,j=np.where(g.mature.values[:,None]<g.release.values[None,:])
        for a,b in [("Sx","S"),("Cx","C"),("Cx","U"),("Cx","hold"),("Cx","Sx")]:
            row=dict(schedule=k,n=len(g),model=a,ref=b)
            for power,label in [(1,"mae"),(2,"mse")]:
                loss=(g[b]-g.truth).abs()**power
                d=loss-(g[a]-g.truth).abs()**power
                delta=d.to_numpy()
                pair=np.argmax(delta[i]+delta[j])
                mask=~np.isin(np.arange(len(g)),[i[pair],j[pair]])
                row[label]=delta.sum()/loss.sum()
                row[label+"_trim"]=delta[mask].sum()/loss[mask].sum()
                row[label+"_a"]=g.day.iloc[i[pair]]
                row[label+"_b"]=g.day.iloc[j[pair]]
            stats.append(row)
            if a=="Cx" and b=="C" and k=="first":metric=row["mse"]
            for L in [1,2]:
                p=test(g,d,L)
                tests.append(dict(schedule=k,n=len(g),model=a,ref=b,block=L,p=p,adjusted=min(1,p*19800)))
    t=pd.DataFrame(tests)
    assert t.adjusted.min()>.05
    out(t,"r1679/tests.csv")
    out(pd.DataFrame(stats),"r1679/controls.csv")
    put("r1679/results.json",dict(n=len(check("first")),paths=len(x),tests=len(t),skill=float(metric),status="REJECTED"))
    print(len(x),len(t),t.p.min())
def match():
    info={}
    for name,other,index,eq,values in [("main","independent",ids,exact,nums),("tests","independent_tests",["schedule","model","ref","block"],["n"],["p"])]:
        def fetch(k):return pd.read_csv("r1679/"+k+".csv").set_index(index).sort_index()
        a=fetch(name);b=fetch(other)
        assert a.index.is_unique and a.index.equals(b.index) and a[eq].eq(b[eq]).all().all()
        assert a[values].notna().all().all() and b[values].notna().all().all()
        diff=(a[values]-b[values]).abs().max()
        assert diff.max()<1e-8,diff
        info[name]=dict(n=len(a),maxdiff=diff.to_dict())
    put("r1679/pairs.json",info)
    print(info)
if __name__=="__main__":run();match()

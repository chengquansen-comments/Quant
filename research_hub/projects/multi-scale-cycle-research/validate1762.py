"""EA-BANK-PRICES 1.2. Test policy changes available after a report reference month."""
from validate1534 import pd,np,test,out
from predict956 import nonoverlap
from update import put
ids=["target","period"]
exact=["day","month","mature","n_train"]
nums=["truth","pending","zero","U","carry","S","C","Sx","Cx"]
def run():
    x=pd.read_csv("r1759/paths.csv.gz",parse_dates=["day","mature"]).query("h==1").copy()
    x["year"]=x.mature.dt.year
    out(x[ids+exact+nums],"r1762/main.csv")
    results=[];checks=[];groups=[];influence=[]
    for k,v in x.groupby("target"):
        sep=nonoverlap(v.assign(origin=v.day,end=v.mature+pd.Timedelta(days=1)))
        i,j=np.where(v.mature.values[:,None]<v.day.values[None,:])
        passed=0
        for model,ref in [("Sx","S"),("Cx","C"),("Cx","zero"),("Cx","pending"),("pending","zero"),("pending","U"),("pending","carry")]:
            meta=dict(target=k,model=model,ref=ref,n=len(v))
            item=dict(**meta,independent=sep.sum())
            for power,label in [(1,"mae"),(2,"mse")]:
                loss=(v.truth-v[ref]).abs()**power
                diff=loss-(v.truth-v[model]).abs()**power
                vec=diff.to_numpy();peak=np.argmax(vec[i]+vec[j])
                mask=~np.isin(np.arange(len(v)),[i[peak],j[peak]])
                def gain(q):return diff[q].sum()/loss[q].sum()
                item[label]=gain(v.year.notna())
                item[label+"_trim"]=gain(mask)
                item[label+"_sep"]=gain(sep)
                item[label+"_episode"]=min(gain(v.episode!=g) for g in v.episode.unique())
            if model=="Cx" and ref=="C":effect=item["mse"]
            if ref=="zero" and model=="pending":
                for e,g in v.groupby("episode"):
                    influence.append(dict(target=k,episode=e,n=len(g),moves=g.pending.ne(0).sum(),
                         sum=diff[g.index].sum(),share=diff[g.index].sum()/diff.sum(),omit=gain(v.episode!=e)))
            results.append(item)
            for block in (1,2):
                p=test(v,diff,block)
                adj=min(1.,112*p);passed+=int(adj<=.05)
                checks.append(dict(**meta,block=block,p=p,adjusted=adj))
        assert min(v[v.pending>0].episode.nunique(),v[v.pending<0].episode.nunique())<3
        groups.append(dict(target=k,n=len(v),skill=float(effect),passed=passed,status="BLOCKED"))
    out(pd.DataFrame(checks),"r1762/tests.csv")
    out(pd.DataFrame(results),"r1762/controls.csv")
    out(pd.DataFrame(influence),"r1762/episodes.csv")
    put("r1762/results.json",dict(n=len(x),tests=len(checks),groups=groups))
    print(groups,len(x),len(checks),pd.DataFrame(checks).p.min())
def match():
    info={}
    for name,other,index,eq,values in [("main","independent",ids,exact,nums),("tests","independent_tests",["target","model","ref","block"],["n"],["p"])]:
        def fetch(k):return pd.read_csv("r1762/"+k+".csv").set_index(index).sort_index()
        a=fetch(name);b=fetch(other)
        assert a.index.is_unique and a.index.equals(b.index) and a[eq].eq(b[eq]).all().all()
        assert a[values].notna().all().all() and b[values].notna().all().all()
        gap=(a[values]-b[values]).abs().max()
        assert gap.max()<1e-8,gap
        info[name]=dict(n=len(a),maxdiff=gap.to_dict())
    put("r1762/pairs.json",info)
    print(info)
if __name__=="__main__":run();match()

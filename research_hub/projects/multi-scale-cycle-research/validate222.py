import subprocess
from implied221 import data,predict,pd,np,Path,score,write
from conditional23 import bootstrap
from update import put
freeze="224b7308b5fc3db0a50fae609acb4890a6182d47"
for file in ["freeze222.md","design220.md","implied221.py","calendar28.py","r221/scores_by_loss.csv","r173/pages.csv"]:
    assert subprocess.check_output(["git","show",freeze+":./"+file]).replace(b"\r\n",b"\n")==Path(file).read_bytes().replace(b"\r\n",b"\n")
def phases(z):
    groups=[]
    for j in range(30):
        last=pd.Timestamp.min
        days=[]
        for t,d in z.iloc[j:].end.items():
            if t>=last:
                days.append(t)
                last=d
        groups.append(days)
    return groups
def run():
    z=predict(data("BTCUSDT"))
    ref=pd.read_csv(".local/r221-BTCUSDT.csv",parse_dates=[0,"end","last_train_end"],index_col=0)
    assert z.index.equals(ref.index) and np.allclose(z.target,ref.target,atol=1e-12,rtol=0)
    z.to_csv(".local/r222.csv",lineterminator="\n",index_label="day")
    groups=phases(z)
    out=dict(freeze=freeze,status="BLOCKED",n=len(z),separated=len(groups[0]),tests={},
        first=z.index[0].date().isoformat(),last=z.index[-1].date().isoformat())
    rows=[]
    for measure in ["log_MSE","QLIKE"]:
        loss=pd.DataFrame({k:(z["log_"+k]-np.log(z.target)).pow(2) if measure=="log_MSE" else score(z.target,z[k])
            for k in ["S","C","Splus","Cplus","iv","blend","U","lag"]})
        annual=loss.groupby(loss.index.year).sum()
        for b in ["S","C"]:
            x=b+"plus"
            def gain(t):
                return 1-t[x]/t[b]
            p={}
            for length in [60,90]:
                v=bootstrap((loss[b]-loss[x]).values,block=length)
                v["adjusted"]=min(1,v["p"]*16)
                p[str(length)]=v
            y=gain(annual)
            stats=dict(skill=gain(loss.sum()),vs_iv=1-loss[x].sum()/loss.iv.sum(),vs_blend=1-loss[x].sum()/loss.blend.sum(),
                loss=loss.mean().to_dict(),annual=y.to_dict(),min_year=gain(annual.rsub(loss.sum(),axis=1)).min(),
                omit60=gain(loss.rolling("60D").sum().rsub(loss.sum(),axis=1)).min(),bootstrap=p)
            sub=[gain(loss.loc[dates].sum()) for dates in groups]
            for j,g in enumerate(groups):
                rows.append(dict(metric=measure,base=b,offset=j,n=len(g),skill=sub[j]))
            stats.update(min_phase=min(sub),max_phase=max(sub),positive_phases=int(sum(v>0 for v in sub)))
            stats["failed"]=[k for k,ok in dict(sample=len(groups[0])>=100,gain=stats["skill"]>=.01,
                iv=stats["vs_iv"]>0,blend=stats["vs_blend"]>0,years=y.min()>0,min_year=stats["min_year"]>0,
                omit=stats["omit60"]>0,p60=p["60"]["adjusted"]<=.05,p90=p["90"]["adjusted"]<=.05).items() if not ok]
            out["tests"][b+"_"+measure]=stats
            print(b,measure,stats["skill"],stats["vs_iv"],min(sub),max(sub),p["60"]["adjusted"],p["90"]["adjusted"],stats["failed"])
    assert out["separated"]<100
    Path("r222").mkdir(exist_ok=True)
    write(pd.DataFrame(rows),"r222/phases.csv")
    put("r222/results.json",out)
if __name__=="__main__":
    run()

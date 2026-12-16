"""Fixed legacy clocks for initial training, score exact timestamp observations only."""
from loans1014 import pd,np,out,paths,variables,groups,indices,gzip,Path,nonoverlap
items=["asset","regime","measure","added","h"]
def load(name):
    d=pd.read_csv(name)
    for k in ["origin","end","mature"]:d[k]=pd.to_datetime(d[k],utc=True,format="mixed")
    return d
def run():
    raw=load(".local/loans1010.csv")
    past=load(".local/legacy1016.csv")
    initial=load("r1011/origins.csv.gz")
    cal=pd.read_csv("r1009/inputs.csv",index_col="quarter")
    assert set(initial.period)<=set(cal.index) and sorted(set(past.period))[-1]<min(raw.period)
    original={k:v for k,v in initial.groupby(items)}
    scores=[];compare=[];paths_out=[]
    for clock in ["page_day","deferred"]:
        x=pd.concat([past[past.clock==clock].drop(columns="clock"),raw],ignore_index=True)
        d=pd.concat([v for k,g in x.groupby(groups,sort=False) for v in paths(g,k)],ignore_index=True)
        assert set(d.period)<=set(cal.index) and (d["last"]<d.origin).all()
        assert d.n_train.min()>=30
        delayed={k:v for k,v in d[d["mode"]=="delay"].groupby(items)}
        primary=d[d["mode"]=="base"].copy()
        primary["clock"]=clock
        paths_out.append(primary)
        for k,v in primary.groupby(items):
            meta=dict(zip(items,k),clock=clock)
            b=original[k]
            same=v.merge(b,on="period",suffixes=("","_old"),validate="one_to_one")
            assert len(same)==len(b)
            for col in ["origin","end","mature"]:
                assert (same[col]==same[col+"_old"]).all()
            assert abs(same.truth-same.truth_old).max()<1e-8 and (same.n_train==same.n_train_old+14).all()
            info=indices(v,delayed[k])
            scores.append(dict(**meta,**info))
            for scope,w in [("old",b),("shared",same),("extra",v[~v.period.isin(b.period)])]:
                loss=w[variables].sub(w.truth,axis=0).pow(2).mean()
                compare.append(dict(**meta,scope=scope,n=len(w),first=w.origin.min(),last=w.origin.max(),
                           S_gain=1-loss.Sx/loss.S,C_gain=1-loss.Cx/loss.C,**loss.to_dict()))
        print(clock,len(primary),flush=True)
    frame=pd.concat(paths_out,ignore_index=True)
    out(frame.groupby(["clock","regime","asset","h","measure","added"]).agg(n=("period","size"),
        first=("origin","min"),last=("origin","max"),minimum=("n_train","min")).reset_index(),"r1017/replay.csv")
    Path("r1017/paths.csv.gz").write_bytes(gzip.compress(frame.to_csv(index=False,float_format="%.12g",lineterminator="\n").encode(),compresslevel=6,mtime=0))
    pairs=pd.DataFrame(compare)
    out(pairs,"r1018/shared.csv")
    v=pd.DataFrame(scores)
    out(v,"r1019/metrics.csv")
    summary=[]
    target=["asset","measure","added","h"]
    for k,s in v.groupby(target):
        mask=np.ones(len(pairs),dtype=bool)
        for field,val in zip(target,k):mask&=(pairs[field]==val)
        common=pairs[mask&(pairs.scope=="shared")]
        assert len(s)==len(common)==4
        support=not s.outcome.eq("BLOCKED").any()
        stable=bool(s.pass_screen.all() and (common[["S_gain","C_gain"]]>0).all().all())
        row=dict(zip(target,k),id="SLX-"+"-".join(map(str,k)),n=s.n.min(),independent=s.independent.min(),
                     skill=s.C_gain.min(),max_gain=s.C_gain.max(),S_min=s.S_gain.min(),S_max=s.S_gain.max(),
                     shared_min=common.C_gain.min(),shared_max=common.C_gain.max(),passes=int(s.pass_screen.sum()),
                     pass_screen=stable,outcome="BLOCKED" if not support else "EXPLORATORY" if stable else "REJECTED")
        summary.append(row)
    results=pd.DataFrame(summary)
    out(results,"r1020/scores.csv")
    print(results.groupby("outcome").size())
    print(v[v.pass_screen][items+["clock","n","C_gain","S_gain"]])
if __name__=="__main__":run()

"""POLICY-CONTROLS 1.0. Full factorial replacement at fixed forecasts and labels."""
from policy992 import pd,np,out,prices,keys,ridge,panel
from itertools import permutations
def run():
    a=panel()
    a=a[a.left==0].copy()
    market,clock,_=prices()[0]
    old=pd.read_csv("r989/paths.csv")
    old=old[(old.left==0)&old.legacy]
    matched={k:set(g.period) for k,g in old.groupby(["asset","h"])}
    ref=pd.read_csv("r990/old.csv")
    tests=[];full=[];splits=[];checks=[];actions=[]
    for labels,g in a.groupby(keys):
        asset,regime,left,h=labels
        g=g.reset_index(drop=True)
        dates=pd.to_datetime(g.period)-pd.to_timedelta(93 if regime=="slow" else 1,unit="D")
        k=market.index.searchsorted(dates,side="right")-1
        assert (clock[k]<pd.DatetimeIndex(g.origin)).all()
        for days in [5,21,63,252]:
            ret=market[asset].diff(days).to_numpy()[k]
            vol=market[asset].diff().pow(2).rolling(days).mean().pow(.5).to_numpy()[k]
            assert (vol>0).all()
            if days!=5:
                assert abs(ret-g[f"ret{days}"]).max()<1e-8
                assert abs(np.log(vol)-g[f"vol{days}"]).max()<1e-8
            g[f"r{days}"]=ret;g[f"v{days}"]=vol;g[f"l{days}"]=np.log(vol)
        info=dict(zip(keys,labels))
        pos=np.flatnonzero(g.period.isin(matched[asset,h]))
        y=g.y.to_numpy()
        train=np.searchsorted(g.mature.to_numpy(dtype="datetime64[ns]"),g.origin.to_numpy(dtype="datetime64[ns]"),side="left")
        assert min(train[pos])>=30 and (g.mature.iloc[train[pos]-1].values<g.origin.iloc[pos].values).all()
        legacy=g.iloc[pos].copy()
        legacy["shared"]=legacy.period.isin(matched[asset,252])
        prev=ref[(ref.asset==asset)&(ref.regime==regime)&(ref.h==h)].iloc[0]
        assert len(pos)==prev.n
        for mask in range(8):
            terms=[21,63,252 if mask&1 else 5]
            cols=["r"+str(j) for j in terms]+[("l" if mask&2 else "v")+str(j) for j in terms]
            if mask&4:cols+=["trailing365","trailing93","last_action"]
            pred=[]
            for add in [[],["action"]]:
                X=g[cols+add].to_numpy()
                pred.append(np.array([ridge(X[:train[i]],y[:train[i]],X[i]) for i in pos]))
            err=(np.array(pred)-y[pos])**2
            if mask in [0,7]:
                key="old_" if not mask else "new_"
                dif=max(abs(err[0].mean()-prev[key+"C"]),abs(err[1].mean()-prev[key+"Cx"]))
                assert dif<1e-8
                checks.append(dict(**info,mask=mask,n=len(pos),difference=dif))
            legacy[f"base{mask}"]=err[0]
            legacy[f"add{mask}"]=err[1]
        for scope,b in [("legacy",legacy),("common",legacy[legacy.shared])]:
            for era,v in [("all",b)]+list(b.groupby("era")):
                if not len(v):continue
                meta=dict(**info,scope=scope,era=era,n=len(v))
                values={}
                for mask in range(8):
                    base=v[f"base{mask}"].mean();plus=v[f"add{mask}"].mean()
                    gain=1-plus/base
                    values[mask]=np.array([gain,base-plus,base,plus])
                    full.append(dict(**meta,mask=mask,L=bool(mask&1),T=bool(mask&2),P=bool(mask&4),gain=gain,edge=base-plus,C=base,Cx=plus))
                effects=np.zeros((3,4))
                for order in permutations(range(3)):
                    prior=0
                    for j in order:
                        after=prior|(1<<j)
                        effects[j]+=(values[after]-values[prior])/6
                        prior=after
                assert np.allclose(effects.sum(axis=0),values[7]-values[0],atol=1e-10)
                for name,e in zip(["history","log","policy"],effects):
                    splits.append(dict(**meta,block=name,shift=e[0],loss_change=e[1],baseline_change=e[2],augmented_change=e[3]))
                tests.append(dict(**meta,initial=values[0][0],policy_only=values[4][0],final=values[7][0],
                    history=effects[0,0],transform=effects[1,0],policy=effects[2,0]))
        for field in ["side","run"]:
            for val in sorted(legacy[field].unique()):
                if field=="run" and not val:continue
                sel=legacy[field].eq(val)
                for op,rows in [("keep",legacy[sel]),("omit",legacy[~sel])]:
                    actions.append(dict(**info,field=field,value=val,op=op,n=len(rows),
                        gain=1-rows.add4.sum()/rows.base4.sum(),old=1-rows.add0.sum()/rows.base0.sum()))
    out(pd.DataFrame(checks),"r998/reproduction.csv")
    out(pd.DataFrame(full),"r999/all.csv")
    out(pd.DataFrame(splits),"r1000/effects.csv")
    out(pd.DataFrame(actions),"r1001/actions.csv")
    out(pd.DataFrame(tests),"r1002/summary.csv")
    print(max(a["difference"] for a in checks))
if __name__=="__main__":run()

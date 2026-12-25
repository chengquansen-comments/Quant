"""Matched opening states and single/three-event stress for the two new rules. Historical diagnostics."""
from .z8_j29_run_r3 import *
from .z8_j29_checks_r3 import cached
from .z8_j27_sol_net import detail as solnet
from .z8_j17_evidence import blocks
check29=home.with_name('z8-j29-paired_20261225')
def run():
    check29.mkdir(exist_ok=True)
    p=read_json(root/'protocol.json')
    ex=data(solnet,'episodes')
    groups={c:sorted([u for u in ex if u['cost']==c and u['phase']=='pre'],key=lambda r:float(r['isolated']))[:3]for c in cost}
    p.update(strategy_id='Z8.J29-paired',variants={f'Z8.J29-switch-{k[3:6]}@0.1.0':k for k in [j25,*primary]},
        scoring='事后诊断。比较实际和虚拟双币、承接同一J01资金库存开账。对各成本早期J25最亏一次与前三次所在激活区间用J01代替J25，其余日期重算。对各自J01做配对63和126期、5000次区块重抽。非新策略，不能追认为独立前瞻。',
        parameters=dict(drop={c:[q['id']for q in g]for c,g in groups.items()}),data_visibility=dict(parent={q.name:verified(q)for q in [solnet,root,alt,match26]},code=digest(Path(__file__))))
    freeze(check29,p)
    boot(cached());ds=du.dates
    trials=[];bootstrap=[];metrics0=[];conditional=[];replays=[]
    for kind,folder in [('three',root),('two',alt)]:
        idx,z=load(folder)
        if kind=='two':
            for c in cost:
                with np.load(basket/(c+'_two.npz'))as o:
                    set_two(c,o);du.control[c]=controls(c,o['dyn25'])
        for c in cost:
            j=idx[j1,c,'normal']
            base=z['nav'][j]
            if kind=='three':
                for n in [1,3]:
                    sch={}
                    for rec in groups[c][:n]:
                        sch[ds.index(rec['signal'])]=j1;sch[ds.index(rec['stop'])]=j25
                    result=engine(c,j25,schedule=sch)
                    print('omission',c,n,result.nav[split]/base[split]-1,flush=True)
                    trials.append(dict(basket=kind,cost=c,tag='omit'+str(n),key=j25,end=result.nav[split]/base[split]-1))
                    replays.append(result.nav)
            for k in probe:
                i=idx[k,c,'normal']
                for label,l,h in [('all',0,1300),('pre',0,982),('post',982,1300)]:
                    for ref in refs:
                        u=idx[ref,c,'normal']
                        m=metrics(z,i,u,ds,l,h,c)
                        metrics0.append(dict(basket=kind,cost=c,key=k,ref=ref,phase=label,**m))
                    if k!=j1:
                        for n in [63,126]:
                            s=blocks(np.diff(np.log(z['nav'][i,l:h+1]/base[l:h+1])),n,np.random.default_rng(282925))
                            bootstrap.append(dict(basket=kind,cost=c,key=k,phase=label,n=n,positive=np.mean(s>0.),p05=np.quantile(s,.05),p95=np.quantile(s,.95)))
                if k==j1:continue
                for rec in [r for r in ex if r['cost']==c and r['phase']=='all']:
                    a,b=[ds.index(rec[n])for n in ['signal','settle']]
                    conditional.append(dict(basket=kind,cost=c,key=k,id=rec['id'],signal=rec['signal'],settle=rec['settle'],relative=(z['nav'][i,b]/base[b])/(z['nav'][i,a]/base[a])-1))
                result=engine(c,j1,schedule={split:k});v=result.nav
                np.testing.assert_array_equal(v[:983],base[:983])
                cal=result.calendar[du.ctx[c,'funded'].ix[split]:]
                rel=v[-1]/base[-1]-1
                if k==j25:
                    ref=next(q for q in data(match26,'decomp')if (q['cost'],q['basket'])==(c,kind))
                    assert abs(rel-float(ref['same_J01']))<1.e-10
                trials.append(dict(basket=kind,cost=c,tag='same',key=k,end=rel,dd=max(1-cal/np.maximum.accumulate(cal)),ann=gate.engine.nav_stats(v[982:],ds[982:])['cagr']))
                replays.append(v)
                print(kind,c,k,rel,flush=True)
    store(check29/'paths.npz',dates=ds,nav=np.stack(replays))
    for name,rr in [('trials',trials),('blocks',bootstrap),('baskets',metrics0),('matched_events',conditional)]:rowsave(check29,name+'.csv',rr)
    finish(check29,dict(paths=len(trials),forward=0));print(verified(check29))
if __name__=='__main__':run()

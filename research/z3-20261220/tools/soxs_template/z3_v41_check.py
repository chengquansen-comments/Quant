"""Post-hoc influence audit: restore the original quote only, never delete a market return."""
from .z3_v50_replay import *
from . import z3_v50_replay as sell
from .z3_v35_replay_r2 import part
OUT41=ROOT/'z3-v41-influence_20261223'
def run():
    ds,plans=paths();i=ds.index(HYPE)
    OUT41.mkdir(exist_ok=True)
    studies=[first41,sell]
    proto=read_json(ROOT18/'protocol.json')
    proto.update(strategy_id='z3-v41-influence',variants={k:s.NEW[k] for s in studies for k in s.GROUPS},
        scoring='补充影响度检验。每个中心版本与正式V18按各共同收盘收益的现金差取双成本平均。按正贡献从高到低选出最多三轮，分别在最大一轮、最多三轮、2024-08-02这一轮改用V18并重放。按无HYPE及有HYPE再各自撤三轮。选中收益期和发单期可能存在库存传导差异。事后标签仅诊断，不给新选型打分。')
    proto['parameters']=dict(reference=B,focus='2024-08-02',number=3)
    proto['data_visibility'].update(code=digest(Path(__file__)),sources={s.ROOT18.name:z.pool.shared.old.verified(s.ROOT18) for s in studies})
    jm.write_frozen(OUT41/'protocol.json',proto)
    out={};ledger={};cases={}
    lines=['# 08 时动态报价逐轮信号撤销 @0.1.0','','现金差 U，相对 '+B+'。仅将相应收盘决策对应的首挂切回原价，不删行情。只作为事后诊断。','','|版本|成本|全期|撤最佳|撤前三|只撤 2024-08-02|前段撤前三|后段撤前三|','|---|---|---|---|---|---|---|---|']
    for s in studies:
        paths0=read_json(s.ROOT18/'ledger.json')['paths']
        def cash(nav):return SIZE*np.diff(nav)/nav[:-1]
        def diff(k,c):return cash(paths0[k][c]['nav'])-cash(paths0[B][c]['nav'])
        tasks=[]
        for k in s.GROUPS:
            scores=sum(diff(k,c) for c in COST)/len(COST)
            rank=[int(j) for j in np.argsort(-scores) if scores[j]>1e-7]
            picks=dict(best=rank[:1],top=rank[:3],aug=[ds.index('2024-08-02')],pre=[j for j in rank if j<i][:3],post=[j for j in rank if j>=i][:3])
            v=out[k]=dict(signals={t:[ds[j] for j in days] for t,days in picks.items()})
            for c in COST:
                v[c]=dict(full=float(diff(k,c).sum()))
                for tag,idx in picks.items():tasks.append((k,c,'influence'+tag,[(j,j+1,B) for j in idx]))
        with ProcessPoolExecutor(max_workers=5,initializer=s.init) as pool:s.run_batch(tasks,pool)
        for k,c,tag,idx in tasks:
            nav=s.load0(k,c,tag)['path']['nav']
            delta=cash(nav)-cash(paths0[B][c]['nav'])
            name=tag[9:]
            out[k][c][name]=float((delta[:i] if name=='pre' else delta[i:] if name=='post' else delta).sum())
            ledger[k+'/'+c+'/'+name]=nav
        for k in s.GROUPS:
            for c in COST:
                rec=out[k][c]
                lines.append('|'+k+'|'+c+'|'+'|'.join(f'{rec[t]:+.2f}' for t in ('full','best','top','aug','pre','post'))+'|')
        # Inspect frozen decisions on the most influential date with simulated prices only.
        s.init()
        for k in ([B,first41.variant(46)] if s==first41 else [sell.variant(50),sell.variant(51)]):
            m=s.market;day=ds.index('2024-08-02')
            sim=s.sims['normal']
            mt,dead=s.prev35.clock(m,s.marks,[B]*len(ds),False)
            sim.__globals__.update(policies=[k]*len(ds),vols=s.vols,deadlines=dead,marks=s.marks,proxy=False,signal=s.features['fixed'])
            st,res=sim(mt,ds,*plans['main'],x.Z1.FEES['main'],REF,seed=SIZE,fixed=True,full=True)
            np.testing.assert_array_equal(res['nav'],paths0[k]['main']['nav'])
            cases[k]=[]
            for oid,order in enumerate(res['orders']):
                if order[0]!=ds[day]:continue
                j=order[2];r,u,dn,scale=s.features['fixed'][day,j]
                cases[k].append(dict(symbol=SYMS[j],side='SELL' if order[4]<0 else 'BUY',first=order[9][0][2],
                    quantity=abs(order[4]),filled=order[6],usd=order[7],ret=float(r),up=float(u),down=float(dn)))
    d.save(OUT41,proto,dict(results=out,august=cases),dict(dates=ds,paths=ledger),lines)
if __name__=='__main__':run()

"""Full family check, including all neighbors and both historical baskets."""
from .z3_v41_check import *
from . import z3_v41_check as check
POOL=ROOT/'z3-v41-all-r2_20261223'
def run():
    POOL.mkdir(exist_ok=True)
    studies=[first41,sell]
    proto=read_json(OUT41/'protocol.json')
    proto.update(strategy_id='z3-v41-all',variants=first41.NEW|sell.NEW,
        scoring='冻结两轮原始配置并集。每项按原13组区间主压平均对数增益撤销最多前三正段，重算后续订单。合并两轮6/8分块PBO仅诊断，DSR见两轮累计可还原历史族。')
    proto['data_visibility'].update(script=digest(Path(__file__)),prior_failure=digest(ROOT/'z3-v41-all_20261223/failed_run.json'),check=z.pool.shared.old.verified(OUT41))
    jm.write_frozen(POOL/'protocol.json',proto)
    res={};navs={};ledger={};full={}
    for mod in studies:
        pr=read_json(mod.ROOT18/'protocol.json')
        paths0=read_json(mod.ROOT18/'ledger.json')
        dates=paths0['dates'];events=pr['parameters']['events'];src=read_json(mod.ROOT18/'results.json')
        tasks=[]
        for k in mod.NEW:
            vals={}
            for c in COST:
                a,b=[np.asarray(paths0['paths'][q][c]['nav']) for q in (k,B)]
                vals[c]=np.diff(np.log(a/b))
                navs.setdefault(k,{})[c]=np.diff(a)/a[:-1]
            score=lambda ev:sum(vals[c][slice(*ev)].sum() for c in COST)
            top=sorted([ev for ev in events if score(ev)>0],key=score,reverse=True)[:3]
            res[k]=dict(top=top)
            if k in mod.GROUPS:assert top==read_json(mod.ROOT18/'ablation.json')['record'][k]['top']
            else:tasks.extend((k,c,'alltop',[(l,r,B) for l,r in top]) for c in COST)
        with ProcessPoolExecutor(max_workers=5,initializer=mod.init) as pool:mod.run_batch(tasks,pool)
        for k in mod.NEW:
            for c in COST:
                p0=mod.load0(k,c,'top'+k if k in mod.GROUPS else 'alltop')['path']
                ledger[k+'/'+c]=p0['nav']
                v=src['results'][k][c]['fixed'];b=src['results'][B][c]['fixed']
                post=part(p0,dates,0,len(dates)-1)
                res[k][c]=dict(full=v['delta'],ex3=post['pnl']-b['pnl'],calmar=post['calmar']-b['calmar'],dd=post['calendar_dd']-b['calendar_dd'],
                    pre=v['phase']['pre']['pnl']-b['phase']['pre']['pnl'],late=v['phase']['post']['pnl']-b['phase']['post']['pnl'])
    i=dates.index(HYPE);names=list(res)
    matrices={c:np.column_stack([navs[k][c] for k in names]) for c in COST}
    pbo={}
    for label,lo,hi in [('full',126,len(dates)-1),('pre',126,i),('post',i,len(dates)-1)]:
        for n in [6,8]:
            pbo[label+str(n)]=gate.audit.pbo({c:m[lo:hi] for c,m in matrices.items()},n,names)
    lines=['# 首挂偏离对照与区间撤销 @0.1.0','','每项相对 '+B+'。保留行情，原 13 组中双成本平均正对数贡献最大三段切回对照，重算此后库存、成交与交易成本。','','|版本|成本|无HYPE差U|有HYPE差U|全期差U|撤三段差U|撤三段Calmar差|','|---|---|---|---|---|---|---|']
    for k,q in res.items():
        for c in COST:
            v=q[c]
            lines.append(f"|{k}|{c}|{v['pre']:+.2f}|{v['late']:+.2f}|{v['full']:+.2f}|{v['ex3']:+.2f}|{v['calmar']:+.3f}|")
    print({k:v['pbo'] for k,v in pbo.items()})
    print('positive after reversion',[(k,round(q['main']['ex3']),round(q['stress']['ex3'])) for k,q in res.items() if all(q[c]['ex3']>0 for c in COST)])
    d.save(POOL,proto,dict(results=res,pbo=pbo),dict(dates=dates,paths=ledger),lines)
if __name__=='__main__':run()

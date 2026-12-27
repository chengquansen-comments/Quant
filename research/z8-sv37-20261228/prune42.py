"""Frozen post-hoc identity checks only. Do not rank any variant by realized profit."""
from replay37 import *
import replay37 as pre
d42=home37/'parity'
single=version(42,'onlyMLRestore');joint=version(42,'threeLess')
def spec(label,items):
    return dict(rules[ref],mode=label,removed=items,net=25-len(items))
variants={ref:rules[ref],single:spec('single',[7]),joint:spec('joint',[5,7,20])}
cases=['normal','delay','partial','stale','half','feedLag','SOXX','SMH','early']
def protocol42():
    p=load(inside/'protocol.json')
    p.update(strategy_id='Z8.SV42',variants=variants,controls=[ref])
    p['data_visibility'].update(first=hashes(inside),full=hashes(portfolio),parity=digest(Path(__file__)))
    p['parameters']=dict(family=list(variants),cases=cases,inventory=core37.LABELS,
        evidence='原#5与#20单删及合删历史同轨。#7控制的是预警后额外恢复，不动风险进入、普通恢复、库存抵扣。首轮见过SV37-restore与SV34-noShallow同轨。')
    p['scoring']='仅核验历史行为，禁止按收益挑选。全数组逐值比较净值/名义/仓位/交易与费用/档位，标注首次分歧，不匹配即否决。同轨时可沿用原组合路径。仅对历史等价断言负责，未做未来有效性或稳健性认证。'
    return p
def run():
    freeze(d42,protocol42())
    print('frozen',digest(d42/'protocol.json'),flush=True)
    src=inspect.getsource(pre.runone)
    src=src.replace("if typ=='original':return ()","if typ in ('original','single'):return ()\n        if typ=='joint':return ('noRegimeRestore','noSahm')")
    src=src.replace("in ('original','trim')","in ('original','trim','single','joint')")
    pre.boot37()
    ctx=dict(vars(pre),rules=variants)
    exec(compile(src,'<frozen parity>','exec'),ctx)
    arr={};idx=[]
    with np.load(inside/'paths.npz')as w:
        arr['dates']=w['dates']
        lookup={(q['cost'],q['case']):str(q['i'])+'_'for q in load(inside/'index.json')if q['key']==ref}
        for c in costs:
            for t in cases:
                for k in variants:
                    i=len(idx)
                    if k==ref:z={f:w[lookup[c,t]+f]for f in ('x','exp','levels','flow','layout','turn')}
                    else:z=ctx['runone']((c,k,t,None))
                    idx.append(dict(i=i,cost=c,case=t,key=k))
                    for f,v in z.items():arr[str(i)+'_'+f]=v
                print(c,t,flush=True)
    npstore(d42,'paths',**arr);write_frozen(d42/'index.json',idx)
    seal_sv.finish(d42,dict(paths=len(idx),orders=False,promotion=False,independent_forward=0))
if __name__=='__main__':
    try:run()
    except Exception as exc:
        if (d42/'protocol.json').exists()and not (d42/'failed_run.json').exists():
            write_frozen(d42/'failed_run.json',dict(protocol_sha256=digest(d42/'protocol.json'),error=str(exc)[:300]))
        raise

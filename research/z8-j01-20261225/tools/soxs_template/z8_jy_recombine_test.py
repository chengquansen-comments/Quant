"""Post-table falsification: one-shift execution and individual age controls."""
from .z8_jy_recombine_equal import *
from .z8_jy_recombine_stress_r1 import S3
Z=loc28('challenge')
@lru_cache(2)
def altRef(c,case):
    # Use the JX109 submission reference with identical quote class and volatility shift.
    axis=j.diag
    m=j.src53.m
    ax=axis.clone(m.engine,{'delayed=late,':'delayed=False,'})
    proxy=d.locally(j.src53.family.engine,m=SimpleNamespace(**(vars(m)|dict(engine=ax))))
    helper=d.locally(j.src53.bind,family=SimpleNamespace(engine=proxy))
    runner=d.locally(guard.trial.engine,src53=SimpleNamespace(bind=helper))
    lookup=lambda k,c,s:dict(np.load(prev.T/f'single-{c}-X109.npz'))
    ref=d.locally(guard.reference.__wrapped__,trial=SimpleNamespace(engine=runner),prior=lookup)
    return ref(c,'delay')
def controller(c,x,s):
    class Control(guard.Control):
        __init__=d.locally(guard.Control.__init__,reference=altRef)
    return d.locally(controller28,guard=SimpleNamespace(**(vars(guard)|dict(Control=Control))))(c,x,'delay')
def run():
    start(Z,'followup',dict(parent=verified(P),stress=verified(S3),compare=verified(M28),memo='已见常态结果，追加JY31与31D的仓龄分腿与5/21期、缩放1.05/1.10控制。单移执行将旧版复合延迟中的报价分类和波动重复平移撤掉，沿用同执行JX109压力对照。逐日核对JY16与D。拆解同倍率差，不作为独立前瞻。',extra=[f'Z8.{k}-{name}@0.1.0'for k in ['JY31','JY31D']for name in ['C','V','age5','age21','low','high']]))
    boot();rows=[]
    for k,c in product(keyset,cost):
        x=d.locally(build,controller28=controller)(c,k,'single')
        if k in ['JY16','JY16D']:
            f=prev.Y if k=='JY16'else prev.YD
            np.testing.assert_allclose(x['nav'],np.load(f/f'{c}-{k}-single.npz')['nav'],rtol=1.e-9)
        name=f'single-{c}-{k}.npz';store(Z/name,**x);rows.append(dict(cost=c,key=k,case='single',file=name))
        if c=='stress':print('single',k,flush=True)
    for k in ['JY31','JY31D']:
        for v in (['C','V'] if k=='JY31'else ['C','V','age5','age21','low','high']):
            for c in cost:
                rule=list(cfg28[k]);f=ages
                if v in ['C','V']:
                    idx=1 if v=='C'else 0
                    f=j.diag.clone(ages,{'        cut=level*.125;':f'        level[{idx}]=0.;cut=level*.125;'})
                elif v.startswith('age'):rule[5]=int(v[3:])
                else:rule[4]=1.05 if v=='low'else 1.10
                x=d.locally(build,cfg28=cfg28|{k:tuple(rule)},ages=f)(c,k)
                name=f'{v}-{c}-{k}.npz';store(Z/name,**x);rows.append(dict(cost=c,key=k,case=v,file=name))
            print(k,v,flush=True)
    rowsave(Z,'index.csv',rows);finish(Z,dict(paths=len(rows),orders=False,forward=0));print(verified(Z))
if __name__=='__main__':run()

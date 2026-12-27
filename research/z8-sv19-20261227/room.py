"""SV22. Post-hoc sensitivity of the advance size to the ordinary rebalance threshold."""
from growth import *
import growth as base,inside
from types import FunctionType
from textwrap import dedent
from tools.market.jm8_v11 import write_frozen
ROOT=base.ROOT
single=ROOT/'reserve';combo=ROOT/'reserve-portfolio'
K=version(22,'room');pair=version(22,'roomFire')
near=[version(22,t) for t in ('third','twoThirds')]
cap={K:.5,pair:.5,near[0]:1/3,near[1]:2/3}
rules={B:base.rules[B],**{k:base.rules[base.K if k==pair else base.W] for k in cap}}
keys=list(rules);family=list(dict.fromkeys(keys+base.family))
def protocol():
    p=load(base.single/'protocol.json')
    p.update(strategy_id='Z8.SV22',variants=rules,controls=[B,V,base.W,base.K,pair])
    p['parameters'].update(primary=K,secondary=pair,family=family,neighbors=near,room=cap,
       premise='看到SV19在3个原周初补差决策日期越过容差门槛后事后提出。以SV12为基准，同时对照SV19。木的试单额外受当前目标缺口超过原容差部分的一半限制，不用未来周首价和下周计划。火仍独立。期望降低跨门槛导致的后续偏离。门槛跨越只有三日，不足以晋升。',
       inventory='SV19主窗对照，当前可见超额的1/3、1/2、2/3分别约束14、9、9个信号日，两成本相同。按原三档冻结不追选。')
    p['data_visibility'].update(code22=digest(Path(__file__)),prior_hash=hashes(base.single),evidence=digest(D/'orders.csv'),audit19=digest(D/'trace19.py'))
    p['scoring']='主版只加木，另验木火与两个邻域。主版13组、逐年、前三、同成本时点/成交冲击、等名义、扩展与504期，累计族沿用上一轮且不重复计票。判据继承SV21，不把同一段挽回计作独立证据。'
    return p
def boot():
    global runner
    inside.boot()
    src=dedent(inspect.getsource(LongChange.long))
    needle="            trigger='wood'"
    assert src.count(needle)==1
    anchor="            change=min(.10*scale*abs(amount),.025*scale*abs(qty),.25*credit)*(.5 if repeat else 1.)"
    assert src.count(anchor)==1
    src=src.replace(anchor,anchor+"""
            excess=max(0.,abs(last['nav']*targets[d][2]/last['close_mark']-qty)-targets[d][3]*last['nav']/last['close_mark'])
            change=min(change,cap[key]*excess)""")
    env=dict(LongChange.long.__globals__,rules=rules,cap=cap)
    exec(compile(src,'<SV22 current tolerance>','exec'),env)
    class Guard(LongChange):
        long=env['long']
    fn=inside.runner
    runner=FunctionType(fn.__code__,dict(fn.__globals__,Size=Guard,run5=single))
def trial(job):return runner(job)
def run():
    freeze(single,protocol())
    print('SV22 frozen',digest(single/'protocol.json'),flush=True)
    aux,arch=mm.reader(base.single);ds=aux['dates'].tolist();d=ds[-1301:]
    paths={};meta=[];folds=[]
    def add(job,z,src):
        c,k,t,plan=job
        assert (c,k,t)not in paths
        meta.append(dict(i=len(meta),cost=c,key=k,case=t,schedule=plan or {},source=src))
        paths[c,k,t]=z
    for (c,k,t),v in arch.items():
        if k in [B,V] and t=='normal' or k==B and t in cases:
            add((c,k,t,None),v,'SV21')
    arch.clear()
    def batch(todo):
        for i,(job,z)in enumerate(zip(todo,pool.map(trial,todo))):
            add(job,z,'new')
            if i%10==0:print(i,job[2],flush=True)
    def nav(c,k):return paths[c,k,'normal']['x'][-1301:,0]
    with ProcessPoolExecutor(int(os.environ.get('SV_SMALL','2')),initializer=boot)as pool:
        batch([(c,k,'normal',None)for k in keys[1:]for c in costs])
        tasks=[(c,K,t,None)for t in cases for c in costs]
        for c in costs:
            signals={q['signal']for q in json.loads(paths[c,K,'normal']['log'])}
            def withdraw(t,span):
                job=(c,K,t,dict.fromkeys(span,B))
                if not signals.intersection(span):add(job,paths[c,K,'normal'],'no intervention')
                else:tasks.append(job)
            for i,(l,h)in enumerate(events):withdraw('omit'+str(i),d[l:h])
            for y in sorted(set(t[:4]for t in d[:-1])):withdraw('year'+y,[t for t in d[:-1] if t[:4]==y])
            for c0 in costs:
                rel=np.log(nav(c0,K)/nav(c0,B));part=[rel[h]-rel[l]for l,h in events]
                top=sorted([i for i,u in enumerate(part)if u>1.e-10],key=lambda i:-part[i])[:3]
                withdraw('remove3_'+c0,[t for i in top for t in d[events[i][0]:events[i][1]]])
        for length in (0,504):
            plan=dict.fromkeys(d[:631],B)
            for i in range(631,len(d)-1,126):
                stop=min(i+126,len(d)-1);l=max(126,i-1-length)if length else 126
                rank={k:min(gate.engine.nav_stats(nav(c,k)[l:i],d[l:i])['calmar']for c in costs)for k in keys}
                win=max(keys,key=rank.get);plan.update(dict.fromkeys(d[i:stop],win))
                folds.append(dict(length=length,start=d[i],end=d[stop],train_start=d[l],train_end=d[i-1],choice=win,rating=rank[win]))
            for c in costs:tasks.append((c,K,'walk'+str(length),plan))
        batch(tasks)
    data=dict(dates=ds)
    for item in meta:
        for name,vec in paths[item['cost'],item['key'],item['case']].items():data[str(item['i'])+'_'+name]=vec
    npstore(single,'paths',**data);save(single,'folds',folds);write_frozen(single/'index.json',meta)
    print('completed',len(meta),flush=True)
if __name__=='__main__':
    try:run()
    except Exception as e:
        if (single/'protocol.json').exists() and not (single/'failed_run.json').exists():
            write_frozen(single/'failed_run.json',dict(protocol_sha256=digest(single/'protocol.json'),error=str(e)[:400]))
        raise

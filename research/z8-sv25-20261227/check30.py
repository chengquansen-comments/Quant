"""SV30: targeted pressure checks on the two near-preservation structures and an equal-group ablation."""
import alt28 as h
import lean_r2 as core
from lean_r2 import *
from tools.market.jm8_v11 import write_frozen
import trial25 as runner
single=ROOT/'check';combo=ROOT/'check-linked'
K=h.code('cross');A=h.code('longSMH')
T=version(30,'cross50');F=version(30,'long50')
rules={K:h.rules[K],A:h.rules[A],T:h.rules[K],F:h.rules[A]}
keys=list(rules)
def protocol():
    p=load(core.single/'protocol.json')
    p.update(strategy_id='Z8.SV30',baseline=B,variants=rules,controls=[V,B,K,A])
    p['parameters'].update(primary=K,secondary=A,sequence=keys,neighbors=[],family=keys,
        followup='已见SV28的独立与组合正常结果后，对交叉两路径与双短单长原版本追加时点反证。唯一新增资金对照为短长等分50/50，去原60/40偏置，其他不动。自初始化按所选权重，保持原归位带宽。无选参、不追认样本外。')
    p['data_visibility'].update(parent=hashes(h.single),main=hashes(core.single),
        source=digest(Path(__file__)),adapter=digest(Path(h.__file__)),base=digest(Path(initial.__file__)))
    p['scoring']='只作诊断，和SV12及V7同窗净终值及日历回撤比较，原版双成本延迟和未成检验，等分作单一结构消融。不作SV30晋级或搜优，未做全验收的版本均属探索。'
    return p
class Equal(Lean):
    __init__=h.clone(Lean.__init__,rules=rules)
    short=h.clone(Lean.short,rules=rules)
    def build(self):
        play=super().build()
        if self.k in (K,A):return play
        v6=play.__globals__['v6'];withg=eng.frequency.with_globals
        def build(*args):
            base=v6.tail.build_replay(*args)
            union=base.__globals__['union_book']
            old=union.__globals__['limit']
            weights=(.25,)*4
            def rewrite(fn,token,content,env):
                src=inspect.getsource(fn)
                assert src.count('/nav-.60')==src.count(token)==1
                scope=dict(fn.__globals__,**env,TARGETS=weights)
                exec(compile(src.replace(token,content).replace('/nav-.60','/nav-.50'),'<SV30 equal allocation>','exec'),scope)
                return scope[fn.__name__]
            custom=withg(union,local_variant=rewrite,limit=select(old,lab=select(old.lab,TARGETS=weights)))
            return withg(base,union_book=custom)
        return withg(play,v6=select(v6,tail=NS(build_replay=build)))
def run():
    freeze(single,protocol());print('frozen',digest(single/'protocol.json'),flush=True)
    runner.boot()
    job=h.clone(runner.runner,Size=Equal,run5=single)
    aux,prior0=mm.reader(core.single);_,check=mm.reader(h.single)
    data=dict(dates=aux['dates']);index=[]
    def store(c,k,t,v,src):
        i=len(index);index.append(dict(cost=c,key=k,case=t,i=i,source=src))
        for n,u in v.items():data[str(i)+'_'+n]=u
    for c in costs:
        for k in (B,V):
            for t in ['normal',*cases]:store(c,k,t,prior0[c,k,t],'main')
    for t in ['normal',*cases]:
        for k in (keys if t=='normal'else [K,A]):
            for c in costs:
                v=job((c,k,t,None))
                if k in [K,A] and t=='normal':
                    for n in ('x','exposure','execution'):np.testing.assert_array_equal(v[n],check[c,k,t][n])
                store(c,k,t,v,'new')
        print(t,flush=True)
    npstore(single,'paths',**data);write_frozen(single/'index.json',index)
    table,_,_=mm.single(single)
    for n,items in table.items():save(single,n,items)
    import seal_sv
    seal_sv.finish(single,dict(paths=len(index),orders=False,promotion=False,forward=0))
if __name__=='__main__':
    try:run()
    except Exception as exc:
        if (single/'protocol.json').exists()and not (single/'failed_run.json').exists():
            write_frozen(single/'failed_run.json',dict(protocol_sha256=digest(single/'protocol.json'),error=str(exc)[:300]))
        raise

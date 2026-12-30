"""Roll two passes on the best inherited gate, with separate configuration seals."""
from .z8_msy_start import *
from . import z8_msy_math as funcs
from itertools import permutations
INPUTS=Y/'B-signals'
def signalpack():
    if (INPUTS/'results.json').exists():valid(INPUTS);return
    seal(INPUTS,'MS95-102-signals',[PLAN,source.I,dest('94')],dict(weights='V7 原先3、20、10、252日窗不变。95仅在3期方向效率仍为正时累加原减速，负值按原速度释放。98只保留当日首档。加密沿用02或去底部多期的03B。99仅用当日上行倾斜12.5点，102去掉倾斜。BTC、底部、准入、名单时点、单币与空篮处理不动。预热段和原双币阶段沿用原分支，不提前使用三币行情。',claim='100与101按当日新增、剩余缺口与上次未消需求的半数取裁剪后的最大值。当期及后续总权重在未成交时为2，与原三期合计相同。相邻衰减为1/3和2/3，沿用旧三期权重。'))
    try:
        audit=[];bundle={c:{}for c in COST}
        for c in COST:
            inp=engine0.inputs(c);ref7=h.market(c)['x'][:,0]
            for positive,once,tag in ((False,False,'baseline'),(True,False,'gain'),(True,True,'gainStep'),(False,True,'plainStep')):
                q=funcs.slope_brake(ref7,positive,once)
                if tag=='baseline':np.testing.assert_allclose(q,inp['voriginal'],atol=1.e-14)
                np.testing.assert_array_equal(q[:1000],funcs.slope_brake(ref7[:1000],positive,once))
                bundle[c]['v'+tag]=q
                audit.append(dict(tag=tag,cost=c,changed=int(sum(abs(q-inp['voriginal'])>1.e-12)),err=0))
        for tag in ['02','03B']:
            ds,op,state,btc,feed,opts=levels.conditions(tag)
            ix=ds.index('2025-09-05')
            raw=np.stack([v for _,v in funcs.coins.decisions(ds,state,btc,feed,op,**opts)])
            for mode in ['one','no']:
                setting=opts|dict(tilt=mode=='one')
                fn=m.d.locally(funcs.coins.decisions,redistribution=funcs.one)
                def calc(seq=ds,f=feed,o=op):
                    return np.stack([v for d,v in fn(seq,state,btc,f,o,**setting)])
                x=calc()
                np.testing.assert_allclose(x[:,0],raw[:,0],atol=1.e-12)
                np.testing.assert_allclose(x.sum(1),raw.sum(1),atol=1.e-12)
                err=0.
                for pp in permutations(range(len(op))):
                    y=calc(f=[feed[t]for t in pp],o=[op[t] for t in pp])
                    err=max(err,float(abs(y[:,np.r_[0,1+np.argsort(pp)]]-x).max()))
                assert err<1.e-10
                for n in [0,1,2]:assert np.isfinite(calc(f=feed[:n],o=op[:n])).all()
                np.testing.assert_allclose(calc(f=feed[:-1],o=op[:-1])[:ix],x[:ix,:-1],atol=1.e-11)
                np.testing.assert_allclose(calc(f=[*feed,{}],o=[*op,ds[0]])[:,:-1],x,atol=1.e-11)
                for upto in (ix,ix+120):np.testing.assert_array_equal(calc(seq=ds[:upto]),x[:upto])
                for c in COST:
                    goal=j.t.make(c,dict(zip(ds,[(r,)for r in x])),982)
                    existing=engine0.inputs(c)[tag]
                    np.testing.assert_allclose(goal[:982],existing[:982],atol=1.e-11)
                    bundle[c][mode+tag]=goal
                    audit.append(dict(tag=mode+tag,cost=c,changed=sum(np.any(abs(goal-existing)>1.e-10,axis=1)),err=err))
        for c in COST:h.store(INPUTS/f'{c}.npz',**bundle[c])
        tab(INPUTS/'input.csv',audit);done(INPUTS,source=choose(newkeys[:4]))
    except Exception as exc:fail(INPUTS,exc);raise

@lru_cache(2)
def pack(c):return dict(engine0.inputs(c))|dict(eng.load(INPUTS/f'{c}.npz'))
def entry(table):
    rules=NS(**(vars(cap)|dict(permit=approve,demand=funcs.claim)))
    inner=m.d.locally(engine0.engine,cap=rules,inputs=pack)
    eng2=NS(late=m.d.locally(engine0.late,engine=inner),early=engine0.early)
    run=m.d.locally(ext.endpoints.__wrapped__,engine0=eng2,cap=rules,approve=approve,trials=table)()
    fn=m.d.locally(ext.late,endpoints=lambda:run)
    return m.d.locally(ext.full,late=fn,endpoints=lambda:run),fn

def play2(c,k,cfg):
    run,fn=entry({k:cfg})
    x,y,tr=run(c,k)
    p=dest(k)
    h.store(p/f'{c}.npz',**x)
    h.store(p/f'normal-{c}.npz',**y,**tr)
    for s in ['half','half3']:
        y,f=fn(c,k,s)
        h.store(p/f'{s}-{c}.npz',**y,**f)

def procedure(k):
    r=int(k)
    b=leaders()[0 if r<=98 else 1]
    if k in ('98','102'):b=choose(newkeys[r-94:r-91])
    a0=saved(b)
    if k=='95':return b,replace(a0,brake='gain')
    if k=='96':return b,replace(a0,crypto='03B')
    if k=='97':return b,replace(a0,brake='gain',crypto='03B')
    if k=='98':return b,replace(a0,brake='gainStep'if a0.brake=='gain'else'plainStep')
    if k=='99':return b,replace(a0,crypto='one'+a0.crypto)
    if k=='100':return b,replace(a0,days=2)
    if k=='101':return b,replace(a0,crypto='one'+a0.crypto,days=2)
    if k=='102':return b,replace(a0,crypto='no'+a0.crypto.removeprefix('one'))
    raise ValueError(k)
def next_loops():
    for k in newkeys[:4]:valid(dest(k))
    signalpack()
    with ProcessPoolExecutor(2)as ex:
        for k in newkeys[4:]:
            b,cfg=procedure(k)
            steps=[INPUTS,dest(str(int(k)-1))]
            if dest(b) not in steps:steps.append(dest(b))
            print('trial',k,'from',b,flush=True)
            runround(ex,k,cfg,steps,dict(parent=b,mode='精简'if int(k)%4==2 else '优化',decision='同窗母版、分段、原成交和两类半量，按00-plan固定规则复核。days=2专指单剩余向量半衰，不是旧两期截断。'),play2)
    print('leaders',leaders(),flush=True)
if __name__=='__main__':next_loops()

"""WX34C. Hold original third-sleeve allocation inputs fixed as a mechanism check."""
from .z8_wx33_budget import *
from . import z8_wx33_budget as budget
import inspect
E=folder('wx34-attribution')
def config():
    p=w.read_json(C/'protocol.json')
    p.update(strategy_id='Z8.WX34C-attribution',strategy_version='1.0.0',data_visibility=dict(source=w.verified(C),funds=w.verified(B),script=w.digest(Path(__file__)),engine=w.digest(Path(budget.__file__))))
    p['parameters']['cash']='事后反证。先逐期保存未加保护J01模拟的第三仓分配输入，再由原分配器按相同输入重放，固定第三仓预留、名义、增强许可。核心交易仍由各自库存及保护额度决定，限额和成交按本身核算。仅归因对照，不能用固定的别仓库存作实盘授权。比较J01共同回撤与反弹阶段实际收益、分仓成本和机会成本，按固定名义对照重算日历回撤。'
    return p
def engine(store0,baseline):
    code=inspect.getsource(budget.replay)
    initial='        return code'
    repl="""        change('reserve,net,marked=original(i,total,shadow,prior_core,common)', '''if control34.recording:
                control34.ref.append((shadow.copy(),prior_core))
            shadow,prior_core=control34.ref[i]
            reserve,net,marked=original(i,total,shadow.copy(),prior_core,common)''')
        return code"""
    assert code.count(initial)==1
    code=code.replace(initial,repl).replace('    def bind():','    state.ref=ledger;state.recording=recording\n    def bind():')
    env=dict(vars(budget),recording=baseline,ledger=store0)
    exec(compile(code,'<WX34 frozen third>','exec'),env)
    return env['replay']
def run():
    E.mkdir(exist_ok=True);w.freeze(E,config());print('sealed',flush=True)
    init();records=[];result=[];detail=[];summ=[]
    for c in w.cost:
        ref=[];b=engine(ref,True)(c,'J')
        np.testing.assert_array_equal(b['nav'],load(B/f'{c}-normal-J.npz')['nav'])
        for k in centers:
            z=load(B/f'{c}-normal-{k}.npz')
            v=b if k=='J'else engine(ref,False)(c,k)
            np.testing.assert_allclose(v['book'][:,4:6],b['book'][:,4:6],atol=1.e-6)
            if k!='J':w.store(E/f'{c}-{k}.npz',nav=v['nav'],cal=v['cal'],book=v['book'])
            for case,cur in [('primary',z),('frozen',v)]+([('matched',load(C/f'{c}-match-{k}.npz'))]if k!='J'else []):
                for ph,l,h in w.spans:
                    m=core.stats(cur,b,l,h);a=cur['book'][l:h]
                    result.append(dict(cost=c,key=k,case=case,phase=ph,**m,reserve=a[:,4].mean()/N,third=a[:,5].mean()/N,
                        tradeFees=a[:,14].sum(),fund=a[:,15].sum(),resize=a[:,16].sum(),thirdFees=a[:,17].sum(),locked=a[:,9].mean()/N))
            signal=z['trace'];r0=core.ret(b);r=core.ret(z);nav=z['nav'];log=np.diff(np.log(nav/b['nav']))
            extra=(signal[:,:,3]-signal[:,:,5]).clip(min=0)
            for i in range(len(signal)):
                records.append(dict(cost=c,key=k,day=ds[i],next=ds[i+1],nav=nav[i]/N,return0=r0[i],ret=r[i],rel=log[i],
                   **{sym+name:signal[i,j0,f]for j0,sym in enumerate(['c','v'])for f,name in enumerate(fields)}))
            for t in w.data(C,'episodes'):
                if t['key']!=k or t['cost']!=c:continue
                i=ds.index(t['peak']);h=ds.index(t['trough']);u=ds.index(t['end']);u3=min(h+3,u)
                gain=lambda v,i,j:v['nav'][j]/v['nav'][i]-1
                detail.append(dict(cost=c,key=k,peak=ds[i],low=ds[h],end=ds[u],until=ds[u3],drop=gain(z,i,h),baseDrop=gain(b,i,h),bounce=gain(z,h,u3),baseBounce=gain(b,h,u3),full=gain(z,h,u),original=gain(b,h,u),delta=log[i:u].sum(),down=log[i:h].sum(),back=log[h:u].sum()))
            for ph,l,h in w.spans:
                t=np.arange(l,h);down=r0[t]<0
                summ.append(dict(cost=c,key=k,phase=ph,exemptC=(extra[t,0]>1.e-9).sum(),exemptV=(extra[t,1]>1.e-9).sum(),
                 startC=extra[t,0].mean(),startV=extra[t,1].mean(),upLog=log[t][~down].sum(),downLog=log[t][down].sum(),
                 recoveries=sum(float(q['full'])<float(q['original'])-1.e-9 for q in detail if q['key']==k and q['cost']==c and l<=ds.index(q['peak'])<h)))
            print(c,k,flush=True)
    for n,a in [('trace',records),('events',detail),('metrics',result),('split',summ)]:w.rowsave(E,n+'.csv',a)
    w.finish(E,dict(forward=0));print(w.verified(E))
if __name__=='__main__':run()

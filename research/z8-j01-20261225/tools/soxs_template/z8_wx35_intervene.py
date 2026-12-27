"""WX35C: does historical diagnosis prescribe a useful intervention? No production changes."""
from .z8_wx35_decision import *
import inspect,textwrap
from . import z8_wx33_budget as f,z2_robustness as rb
X=dest('intervention')
titles=['修复','扩张','转弱','收缩']
cases=['original','prescribed','flat','wood','fire','weak','cool']
def proto():
    p=read_json(B/'protocol.json')
    p.update(strategy_id='Z8.WX35C-intervention',variants={'Z8.WX35C-'+k+'-'+mode+'@1.0.0':mode for k in 'TNG'for mode in cases},
      data_visibility=dict(parent=verified(B),signal=verified(study),origin=verified(f.B),code=digest(Path(__file__)),engine=digest(Path(f.__file__))))
    p['parameters'].update(experiment='WX35B后追加可操作性验证。固定使用已有T、N、G三个失效机制。只问根据历史诊断能否选中一个应减少防守的环节，不再设计入场信号。前252期原样；随后每126期按此前全部日期，把原版本相对J01的对数收益差按修复、扩张、转弱、收缩分开累加。选两档成本均为负且共同损失最大的阶段，若没有则不开。标签只有已完成共同日收益，切点收盘可见。下一段在所选阶段将50%留存降为已测试过的25%，保持原收缩恢复步幅。所有计划从头重放，逐版独立库存和资金。水为退出和占用约束，土、金为保护约束，不强迫其各自对应一个市场阶段。',
     benchmarks='对照原机制和其余4种固定阶段分别降档，另有全程小幅放松对照，按当时训练阶段出现频率折算相同预期留存率，非精确名义匹配。检验下一段全组合净增是否同时胜过原机制、等预期力度、其余时段放松的中位数；日历回撤和尾损不得扩大，压力不得升高。独立按前后段与双成本检验。诊断失败与机会成本保留，不因局部有效而推定可改正式策略。')
    p['scoring']='研究指引挑战，修改在各段均需双成本终值优于原机制且有效强于无时择对照，日历回撤、尾损及压力不恶化，才列为可用。另与J01强基线比较，非替换选拔。'
    return p
def run():
    X.mkdir(exist_ok=True);freeze(X,proto());print('sealed',flush=True)
    m=np.load(study/'clock.npz');phase=m['mix21'][:-1];ds=m['dates'].tolist()
    stamps=[];records=[];paths=[];splits=[];hist=[];basePanel={}
    for c in cost:
        for k in ['J','T','N','G']:basePanel[c,k]=f.load(f.B/f'{c}-normal-{k}.npz')
    f.init()
    for k in 'TNG':
        incr=np.stack([np.diff(np.log(basePanel[c,k]['nav']/basePanel[c,'J']['nav']))for c in cost])
        for band in [5,21,42]:
            reg=m['mix'+str(band)][:-1]
            for ph,l,h in periods:
                for g in range(4):
                    use=np.flatnonzero(reg[l:h]==g)+l
                    for n,c in enumerate(cost):
                        hist.append(dict(key=k,cost=c,band=band,phase=ph,regime=g,n=len(use),log=incr[n,use].sum(),day=incr[n,use].mean()))
        pick=np.full(len(phase),-1);ratio=np.zeros(len(phase))
        for t in range(252,1300,126):
            h=min(1300,t+126);past=np.array([incr[:,:t][:,phase[:t]==g].sum(1)for g in range(4)])
            j=past.max(1).argmin()
            if past[j].max()>=-1.e-10:j=-1
            pick[t:h]=j;ratio[t:h]=np.mean(phase[:t]==j)
            stamps.append(dict(key=k,cut=t,start=ds[t],end=ds[h],choice=int(j),trainingFraction=ratio[t],**{str(g)+c:past[g,n]for g in range(4)for n,c in enumerate(cost)}))
        for c in cost:
            ref=basePanel[c,k];J=basePanel[c,'J']
            for case in cases:
                if case=='original':z=ref
                else:
                    const=ratio if case=='flat'else ((phase==pick)if case=='prescribed'else (phase==cases.index(case)-3))
                    weight=.5-.25*const;weight[:252]=.5
                    # Rebind only a local research copy of the observed controller.
                    code=inspect.getsource(f.Savings.step)
                    code=code.replace("weight=.25 if k.endswith('lo')else .75 if k.endswith('hi')else .5","weight=dose[t]")
                    env=dict(vars(f),dose=weight)
                    exec(compile(textwrap.dedent(code),'<WX35 historical ablation>','exec'),env)
                    agent=type('Diagnostic',(f.Savings,),dict(step=env['step']))
                    z=f.d.locally(f.replay,Savings=agent)(c,k)
                    np.testing.assert_allclose(z['nav'][:253],ref['nav'][:253],atol=1.e-9)
                paths.append([z[t]for t in ['nav','cal','book']])
                for ph,l,h in [('test',252,1300),('pre',252,982),('post',982,1300),('all',0,1300)]:
                    stats=f.core.stats(z,J,l,h);rr=f.core.stats(ref,J,l,h)
                    pressure=lambda a:max(a['book'][l:h,22])
                    records.append(dict(key=k,cost=c,case=case,phase=ph,index=len(paths)-1,vsOwn=stats['multiple']/rr['multiple']-1,vsJ=stats['relative'],dd=stats['dd'],ddChange=stats['dd']-rr['dd'],tailChange=stats['es']-rr['es'],riskChange=pressure(z)-pressure(ref),gross=z['book'][l:h,8].mean()/75000,
                      cagr=stats['cagr'],calmar=stats['calmar'],sharpe=stats['sharpe'],sortino=stats['sortino'],n15=stats['n15'],capture=stats['capture']))
                for q in [r for r in stamps if r['key']==k]:
                    t=q['cut'];h=min(1300,t+126);sl=slice(t,h)
                    delta=np.diff(np.log(z['nav']/ref['nav']))[sl]
                    splits.append(dict(key=k,case=case,cost=c,start=q['start'],end=q['end'],choice=q['choice'],log=delta.sum(),during=delta[phase[sl]==q['choice']].sum()))
                print(k,c,case,flush=True)
    for n,t in [('plan',stamps),('summary',records),('blocks',splits),('attribution',hist)]:rowsave(X,n+'.csv',t)
    store(X/'paths.npz',**{t:np.stack([q[i]for q in paths])for i,t in enumerate(['nav','cal','book'])})
    finish(X,dict(orders=False,forward=0));print(verified(X))
if __name__=='__main__':run()

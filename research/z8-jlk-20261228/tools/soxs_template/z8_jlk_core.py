"""JLS57–60. Frozen Lab rules for order attribution and the SMH recovery state."""
from .z8_jld_audit import *
from . import z8_jld_audit as lab4
from . import z8_jlr_bear as semi5
ctrl=[base,anchor,parent]
def folder5(tag):return R/('z8-jlk-'+tag+'_20261228')
D=folder5('smh');B5=folder5('reconcile')
def lock(f,tag,m,details,links):
    official.identity();f.mkdir(exist_ok=True)
    p=read_json(lab4.auditdir/'protocol.json')
    for loc in [engine.L,engine.X,SV/'inside',JM/'02-targets']:
        assert verify(loc)==p['data_visibility']['sources'][str(loc.relative_to(R))]
    p.update(strategy_id='Z8.JLK-'+tag,strategy_version='0.1.0',variants={k:version(k)for k in [*ctrl,*m]},baseline=version(parent),controls={k:version(k)for k in ctrl},
        parameters=dict(models=m,events=old.blocks,windows=spans,details=details,
        clock='主压10/30基点、资金费及调拨费。固定75000U执行，逐日净收益复合指数和现金另计。共同纽约收盘与UTC20加密日线均完成后决策，原08时报价，第三仓次开。分钟仅判成交，无小时择时。2021-10-06到2026-12-10，2025-09-05分982和318。原生94另起。',test=principles['robustness']),
        scoring='结构至多18组，信号至多30项。双成本较低Calmar选模，年化和原半导体DEEP净贡献不降，日历最大回撤不升，超过20%次数和至少20%天数同时减少，三基线独立，已见历史无晋级。')
    p['data_visibility'].update(links5={a.name:verified(a)for a in sorted(set(links))},scripts5={a.name:digest(a)for a in Path(__file__).parent.glob('z8_jlk*.py')})
    freeze(f,p);print(f.name,flush=True)
tags={'floor':'只保留200线下原深跌许可，普通反弹保持防守至站回长线。',
      'bridge':'200线下深跌与站回20线共用1/3、2/3、全额的进攻阶梯，无趋势斜率或上次等待状态。',
      'fast':'同一确认条件与阶梯，深跌仍按原规则直接进攻。取消斜率与熊市等待。',
      'twoStep':'与bridge相同，合并为1/2和全额。',
      'fourStep':'与bridge相同，按1/4、1/2、3/4、全额。',
      'slow':'站回50线或原深跌允许启动同一三步阶梯。'}
def compact(k,r,weak,prev,age):
    if k=='guarded':return semi5.rule(k,r,weak,prev,age)
    bull=r['bull'];above=r['above200'];deep=r['dd']>=(.20 if bull else .40)
    if (prev=='TOP'and above)or r['top']:return 'TOP','SPY',.90
    if not above and r['dd']<.15:return 'CASH',None,0.
    recover=False if k=='floor'else r['above50'if k=='slow'else 'above20']
    if not above and not (deep or recover):return 'DEFENSE','SMH',.90 if bull else .50
    if above and not bull and r['dd']<.15:return 'NORMAL','SMH',.50
    if bull and weak:return ('RELATIVE','SMH',.99)if above else ('RELATIVE_CASH',None,0.)
    if r['bubble']:return ('BUBBLE','SMH',.5) if above and r['above50'] else ('BUBBLE',None,0.)
    if not above and k!='floor'and not(k=='fast'and deep):
        n={'twoStep':2,'fourStep':4}.get(k,3)
        step=n if prev in ('DEEP','ATTACK','NORMAL')else int(prev[3:])+1 if str(prev).startswith('ADD')else 1
        if step<n:return 'ADD'+str(step),'SOXL',.99*step/n
    return 'DEEP' if not above and deep else 'ATTACK' if r['dd']>=.15 else 'NORMAL','SOXL',.99
def rebuild5():
    sv=semi5.sv
    names=['guarded',*tags]
    m={'JLS59-SMH-'+k:tags.get(k,'原规则核对')for k in names}
    lock(D,'smh',m,dict(reason='保留两条短模块、原方向顶部与泡沫、相对门及杠杆。合并等待与恢复状态，检验简化能否留住原深跌样本。原DEEP全在同一轮危机，阶梯分档，只用历史原20/50/200窗口。阈值不按收益优化。',source=digest(SVD/'replay37.py')),[lab4.auditdir,ZV,stage0,F])
    sv.boot37();semi5.schemes.update({k:semi5.bearspec['guarded'] for k in names})
    sv.rules.update({k:sv.design('middle',up=1.4,gross=.95,down=.5)|dict(mode=k) for k in names})
    vec=sv.bind(semi5.vector,direction=compact)
    fn=sv.bind(sv.runone,vector=vec)
    rows=[];sr=[]
    for k in names:
        st=vec(lambda t:dict(mode=k))('SMH',sv.prev.compiled[0],lambda t:{})
        phase=np.array([st[t][0] for t in d34[:-1]])
        if k=='guarded':np.testing.assert_array_equal(phase,np.load(stage0/'regime.npz')['state'])
        for tag,l,h in spans:
            for v in sorted(set(phase)):sr.append(dict(key=k,phase=tag,name=v,**count(phase[l:h]==v)))
        for c in cost:
            y=fn((c,k,'normal',None));x=y['x'][-1301:];e=y['exp'][-1301:]
            if k=='guarded':
                z=np.load(ZV/f'{c}-guarded.npz')
                for j,t in [('x',x),('e',e)]:np.testing.assert_allclose(t,z[j],atol=1e-8,rtol=1e-10)
            name=f'{c}-{k}.npz';store(D/name,x=x,e=e,phase=phase)
            rows.append(dict(key=k,cost=c,file=name));print(name,flush=True)
    rowsave(D,'index.csv',rows);rowsave(D,'states.csv',sr);finish(D,dict(orders=False,forward=0));print(verified(D))
if __name__=='__main__':
    try:rebuild5()
    except Exception as e:record_failure(D,e);raise


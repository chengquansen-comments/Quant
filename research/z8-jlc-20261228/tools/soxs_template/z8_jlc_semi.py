"""Minimize the carried SMH state, preserving the historical output codes and risk clocks."""
from .z8_jlc_source import *
sv=vsource.sv
methods=dict(exact='只压缩跨日记忆，输出标签、仓位和容忍带不变。',
    no50='去泡沫时的50线二次判断，仍要求在长均线上方。',
    step2='普通反弹改两步，仍需再次许可。',step4='四步邻域。',
    wait='普通反弹保留，去熊市额外一天。',
    floor='长线下只保留深跌进攻，站回长线检查原等待。',
    floor50='同floor但去50线二次判断。',
    unified='相对弱势和泡沫统一到半仓或现金，保留原斜率和等待，仍允许弱区阶梯。',
    unified50='同unified，统一恢复增加原50线限制。',
    unifiedFirst='相对弱势和泡沫优先于等待，半仓或现金。',
    strict='合并两种弱势并保留等待；长线下只准原深跌。',
    strict50='同strict，统一要求站上50线。',
    joint='把等待和过热合并，统一回到长线上半仓或现金，保留相对与弱区阶梯。',
    guard='复用同一个恢复条件，长线下仅深跌，等待与过热统一，保留相对。',
    calm='相对、等待、过热三者统一，保留原深跌与弱区阶梯。',
    calmDeep='同calm，长线下只准深跌。')
def advance(k,r,weak,prior,cold):
    bull=r['bull'];above=r['above200'];deep=r['dd']>=(.20 if bull else .40)
    last=None if r['flip']else prior
    age=0 if r['flip']else cold
    defense=.90 if bull else .50
    restricted=k in ('floor','floor50','strict','strict50','guard','calmDeep')
    if (last=='T'and above)or r['top']:return 'TOP','SPY',.90
    if not above and r['dd']<.15:return 'CASH',None,0.
    if not above and not deep and (restricted or not r['above20']):return 'DEFENSE','SMH',defense
    if above and not bull and r['dd']<.15:return 'NORMAL','SMH',.50
    rel=bull and weak
    cool=not deep and age and (not r['rising20']or (k!='wait'and not bull and age==1))
    def fade():
        ok=above and (k not in ('unified50','strict50')or r['above50'])
        return ('FADE','SMH',.5)if ok else ('FADE_CASH',None,0.)
    if k in ('calm','calmDeep'):
        if rel or cool or r['bubble']:return fade()
    elif k in ('joint','guard'):
        if rel:return ('RELATIVE','SMH',.99)if above else ('RELATIVE_CASH',None,0.)
        if cool or r['bubble']:return fade()
    else:
        combined=k in ('unified','unified50','unifiedFirst','strict','strict50')
        if rel and not combined:return ('RELATIVE','SMH',.99)if above else ('RELATIVE_CASH',None,0.)
        if combined and (rel or (k=='unifiedFirst'and r['bubble'])):return fade()
        if cool:return ('WAIT','SMH',defense)if last=='D'else ('WAIT_CASH',None,0.)
        if r['bubble']:
            if combined:return fade()
            return ('BUBBLE','SMH',.5) if above and (k in ('no50','floor50')or r['above50'])else ('BUBBLE',None,0.)
    if not above and not deep:
        n={'step2':2,'step4':4}.get(k,3)
        step=n if last in ('N','L')else int(last[1])+1 if last and last.startswith('A')else 1
        if step<n:return 'ADD'+str(step),'SOXL',.99*step/n
    return 'DEEP' if not above and deep else 'ATTACK' if r['dd']>=.15 else 'NORMAL','SOXL',.99
def compact_vector(policy):
    def decide(symbol,signals,opts):
        assert symbol=='SMH'
        prior=None;month=None;weak=False;age=0;out={}
        for day,bar in signals.items():
            x=bar[symbol];mode=policy(day)['mode']
            if x['bull']and x['relative']<0:weak=True
            elif month!=day[:7]and x['relative']>=0:weak=False
            month=day[:7]
            state,target,v=advance(mode if mode in methods else 'exact',x,weak,prior,age)
            tol=.20 if state=='NORMAL'and prior=='N'else .05
            age=0 if target=='SOXL'else min(2,1+(0 if x['flip']else age))
            if state=='NORMAL':prior='N'
            elif state=='TOP':prior='T'
            elif state in ('DEFENSE','WAIT'):prior='D'
            elif state=='ADD1':prior='A1'
            elif state=='ADD2'and mode=='step4':prior='A2'
            elif target=='SOXL':prior='L'
            else:prior='B'
            if target==symbol:target,v,tol='SOXS',-v/3,tol/3
            out[day]=(state,target,v,tol)
        return out
    return decide
def boot7():
    sv.boot37();vsource.schemes.update(vsource.bearspec)
    sv.rules.update({k:sv.design('middle',up=1.4,gross=.95,down=.50)|dict(mode=k) for k in methods})
    # Original pre-activation history remains on the frozen V7 implementation.
    original=sv.bind(vsource.vector,direction=vsource.rule)
    def blend(policy):
        def choose(sym,sigs,opts):
            old=original(policy)(sym,sigs,opts);new=compact_vector(policy)(sym,sigs,opts)
            return {t:(new[t]if policy(t)['mode']in methods else old[t])for t in old}
        return choose
    return sv.bind(sv.runone,vector=blend)
def run():
    seal7(V7,'smh',{'JLC-V-'+k:v for k,v in methods.items()},dict(goal='冻结预热、保持两条短模块与外层风险档。对照先确认实际方向和行业净值不变。稀疏深跌与普通反弹分开，不增加急跌日首次买入。',notes='历史可达性单独审计。13个输出状态对后续判断只需六种记忆及原等待期，保留当日原始状态供下游读取。'),[S7,ZV,F])
    fn=boot7();rows=[]
    basefn=sv.bind(vsource.vector,direction=vsource.rule)
    signals=sv.prev.compiled[0]
    original=basefn(lambda t:dict(mode='guarded'))('SMH',signals,lambda t:{})
    for k in methods:
        dec=compact_vector(lambda t:dict(mode=k))('SMH',signals,lambda t:{})
        if k=='exact':
            for t in original:assert dec[t]==original[t],(t,dec[t],original[t])
        phase=np.array([dec[t][0]for t in d34[:-1]])
        eq=np.array([dec[t][1:]!=original[t][1:]for t in d34[:-1]])
        for c in cost:
            r=fn((c,k,'normal',None));x=r['x'][-1301:];e=r['exp'][-1301:]
            with np.load(ZV/f'{c}-guarded.npz')as z:
                if k=='exact':
                    np.testing.assert_array_equal(x,z['x']);np.testing.assert_array_equal(e,z['e'])
                dx=np.max(abs(e-z['e']),axis=1)>1e-10
            store(V7/f'{c}-{k}.npz',x=x,e=e,phase=phase)
            rows.append(dict(key=k,cost=c,history=len(original),before=eq[:982].sum(),after=eq[982:].sum(),exposure=dx.sum(),labels=len(set(phase)),**count(eq)))
            print(k,c,int(eq.sum()),int(dx.sum()),flush=True)
    rowsave(V7,'index.csv',rows);finish(V7,dict(orders=False,forward=0));print(verified(V7))
if __name__=='__main__':
    try:run()
    except Exception as e:record_failure(V7,e);raise


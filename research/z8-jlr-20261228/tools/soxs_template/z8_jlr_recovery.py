"""Second round. Rebuild attack in deep dislocations without repeated shallow triggers."""
from .z8_jlr_sector import *
D3=outp('recovery')
extra={'fresh':(.15,2,True,'normal'),'quick':(.15,1,True,'normal'),'patient':(.15,3,True,'normal'),
       'base':(.15,2,True,'short'),'gas':(.15,2,True,'gear'),'plain':(.15,2,True,'basic'),
       'deep':(.15,2,True,'extreme'),'focus':(.15,2,True,'focus'),'raw':(.15,2,True,'raw')}
def policy(k,r,weak,prev,age):
    level,n,_,style=extra[k]
    bull,above=r['bull'],r['above200'];defense=.90 if bull else .50
    if r['top']or(prev=='TOP'and above):return 'TOP','SPY',.9
    deep=r['dd']>=(.20 if bull else .40)
    if not above and r['dd']<level:return 'CASH',None,0.
    if not above and not deep and (not r['above20'] or style=='extreme'):return 'DEFENSE','SMH',defense
    s='DEEP' if not above and deep else 'ATTACK' if r['dd']>=level else 'NORMAL'
    if s=='NORMAL' and not bull:return s,'SMH',.50
    if bull and weak:return ('RELATIVE','SMH',.99)if above else('RELATIVE_CASH',None,0.)
    if not deep and age and not r['rising20']:
        return ('WAIT','SMH',defense)if prev in ('DEFENSE','WAIT')else ('WAIT_CASH',None,0.)
    if r['bubble']:return ('BUBBLE','SMH',.50) if above and r['above50'] else ('BUBBLE',None,0.)
    if not above and (style!='raw' or not deep):
        prevstep=n+1 if prev in ('ATTACK','DEEP','NORMAL') else int(prev[3:])if str(prev).startswith('ADD')else 0
        step=prevstep+1
        if step<=n:return 'ADD'+str(step),'SOXL',.99*step/(n+1)
    return s,'SOXL',.99
def run():
    params={k:sv.design('middle',up=1.25,down=.75)|dict(mode=k)for k in extra}
    params['plain'].update(gear='original')
    params['gas'].update(up=1.4,gross=.95,down=.5)
    params['focus'].update(up=1.5,gross=.95,down=.5)
    freeze0(D3,'recovery',{'JLR-V2-'+k:v for k,v in extra.items()},dict(reason='见首轮后，区分普通反抽与原深跌进攻。优先保留相对弱势回避和恢复斜率，恢复只在长线下分步，原阈值不变，控制版raw保留原深跌许可作单项消融。base和basic保留原短侧常规调节。其他只留五项。gas和focus为上轮已有外档。',params=params),[V,C])
    sv.boot37();schemes.update(extra);sv.rules.update(params)
    body=inspect.getsource(sv.runone)
    body=body.replace("('original','trim')","('original','trim','base','plain')")
    ns=dict(vars(sv),vector=sv.bind(vector,direction=policy))
    exec(compile(body,'<JLR deep>','exec'),ns)
    rows=[]
    for c in cost:
        mask=abs(np.load(outp('permission-r2')/f'{c}.npz')['reference'])<1.e-11
        for k in extra:
            x=ns['runone']((c,k,'normal',None));e=x['exp'][-1301:];missing=mask&(abs(e)>1.e-10)
            f=f'{c}-{k}.npz';store(D3/f,x=x['x'][-1301:],e=e)
            rows.append(dict(key=k,cost=c,file=f,missing=missing.sum(),multiple=x['x'][-1,0]/x['x'][-1301,0]))
            print(k,c,rows[-1]['missing'],rows[-1]['multiple'],flush=True)
    rowsave(D3,'index.csv',rows);finish(D3,dict(orders=False));print(verified(D3))
if __name__=='__main__':run()


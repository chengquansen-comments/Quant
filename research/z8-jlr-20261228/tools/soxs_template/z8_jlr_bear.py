"""Final recovery test. One waiting rule applies to all weak-market retests."""
from .z8_jlr_recovery import *
from . import z8_jlr_recovery as rc
ZV=outp('bear')
bearspec={'guarded':(1.4,.95,.5,False),'unchanged':(1.25,.9,.75,False),'macro':(1.4,.95,.5,True),'firm':(1.5,.95,.5,False),
 'defend':(1.4,.95,.5,False),'retake':(1.4,.95,.5,False)}
def rule(k,r,weak,prev,age):
    bull=r['bull'];above=r['above200'];deep=r['dd']>=(.20 if bull else .40)
    if (prev=='TOP'and above)or r['top']:return 'TOP','SPY',.90
    if not above and r['dd']<.15:return 'CASH',None,0.
    if not above and not deep and (not r['above20'] or k=='defend'):return 'DEFENSE','SMH',.90 if bull else .50
    if above and not bull and r['dd']<.15:return 'NORMAL','SMH',.50
    if bull and weak:return ('RELATIVE','SMH',.99)if above else ('RELATIVE_CASH',None,0.)
    if not deep and age and (not r['rising20']or (not bull and age==1)):
        return ('WAIT','SMH',.90 if bull else .50)if prev in ('DEFENSE','WAIT') else ('WAIT_CASH',None,0.)
    if r['bubble']:return ('BUBBLE','SMH',.5) if above and r['above50'] else ('BUBBLE',None,0.)
    if not above and (not deep or k=='retake'):
        if prev not in ['NORMAL','ATTACK','DEEP','ADD1','ADD2']:return 'ADD1','SOXL',.33
        if prev=='ADD1':return 'ADD2','SOXL',.66
    return 'DEEP' if not above and deep else 'ATTACK' if r['dd']>=.15 else 'NORMAL','SOXL',.99
def run():
    params={k:sv.design('middle',up=u,gross=g,down=t)|dict(mode=k)for k,(u,g,t,_)in bearspec.items()}
    freeze0(ZV,'bear',{'JLR-V3-'+k:v for k,v in bearspec.items()},dict(source='第二轮弱区回撤较大。恢复母版在熊市初次复位至少等一收盘及按原状态回到防守或现金，保留原深跌许可，普通反抽采用分步。保持原进攻、1.4和1.5已有档位分开。macro加回原短侧常规修正，计入成本。',params=params),[D3,outp('joint'),outp('funds')])
    sv.boot37();schemes.update(bearspec);sv.rules.update(params)
    code=inspect.getsource(sv.runone).replace("('original','trim')","('original','trim','macro')")
    ns=dict(vars(sv),vector=sv.bind(vector,direction=rule))
    exec(compile(code,'<bear-retest>','exec'),ns)
    rows=[]
    for c in cost:
        mask=abs(np.load(outp('permission-r2')/f'{c}.npz')['reference'])<1.e-11
        for k in bearspec:
            x=ns['runone']((c,k,'normal',None));e=x['exp'][-1301:];m=mask&(abs(e)>1.e-10)
            f=f'{c}-{k}.npz';store(ZV/f,x=x['x'][-1301:],e=e)
            rows.append(dict(key=k,cost=c,file=f,missing=m.sum(),multiple=x['x'][-1,0]/x['x'][-1301,0]))
            print(rows[-1],flush=True)
    rowsave(ZV,'index.csv',rows);finish(ZV,dict(orders=False));print(verified(ZV))
if __name__=='__main__':run()


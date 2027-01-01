"""Aggregate the current 200% decision and retain 100% warning-day counts."""
from .z8_mua_metrics import *
from .z8_mua_family150 import family150
from . import z8_mua_line150 as oldLine
from .z8_mua_line150 import rev,primary
check150=home/'17b-check150'
line=2.
version='Z8.MS214-risk200@0.1.0'
scope='按用户新指令将三仓研究的压力峰值上限从150%更新到200%。100%起预警，超过200%计超限。覆盖1.3倍综合压力和1.5倍固定执行本金冲击，不更改已冻结的策略、交易许可、风险审批和成本。以原始路径重新计数，比较两个口径。'
peak150=home/'16b-peak150';audit200=home/'20b-review200';previous=home/'19-audit150'
def review(tab):
    k=primary()
    def checkit(title,value,note):
        tab['gates'].append(dict(key=k,gate=title,status=rb.gate(value),rule=note))
    def allof(rows,fn,count=2):return all(fn(q)for q in rows)if len(rows)==count else None
    def pos(q):return float(q['relative'])>1.e-10 and float(q['excessCM'])>1.e-10
    def col(p,title):return pick(table(p,title),key=k)
    fitrows=col(matched,'fit');data=col(metrics,'metrics');win=col(metrics,'windows')
    ex0=col(metrics,'concentration');union=tab['union'];sc=table(stress,'compare')+table(peak150,'comparison');controls0=table(check150,'replay')
    baseRows=table(tests,'replay')
    warm=pick(table(rev,'regular'),phase='actual',mode='raw')
    assert all(float(y['peak'])<=line and float(y['heavy'])<=line for y in warm)
    for q in baseRows:
        if q['case'] in ('roll','expand'):
            controls0.extend([q,{**q,'case':q['case']+'Safe'}])
    checkit('HYPE-floor',allof(col(metrics,'hype'),lambda v:v['status']=='通过',4),'原与配平四组终值、Calmar不低，日历最大回撤不增。缺项不得通过')
    for comp in [B,D,J,E]:
        checkit('pre-'+comp,one(col(metrics,'dual'),ref=comp)['passBoth']=='True','无HYPE执行段原和配平在两个成本下均保住终值和Calmar、回撤不升')
    checkit('match',allof(fitrows,lambda q:int(q['match'])==1),'训练波动与正式、母版误差均不超过0.5%')
    ref0=pick(data,phase='actual',mode='raw',ref=B)
    checkit('material',all(float(q['cagr'])-float(q['refYear'])>=.20 for q in ref0)or all(float(q['refDD'])-float(q['dd'])>=.05 for q in ref0),'原倍率双档年化至少加20点或回撤至少少5点')
    for u in modes:
        for g in (B,D):
            for ph in ('actual','dual','post','late'):
                label=u+'-'+g+'-'+ph
                r=pick(data,phase=ph,mode=u,ref=g)
                checkit(label,allof(r,lambda q:pos(q)and float(q['dd'])<=float(q['refDD'])+1.e-10 and float(q['sortino'])>=float(q['refSort'])-1.e-10),'净年化和共同收盘Calmar双胜，最大回撤及索提诺不退')
                for w in [126,252]:
                    rows=pick(win,phase=ph,mode=u,ref=g,width=w)
                    checkit(label+'-'+str(w),allof(rows,lambda r:r['status']==rb.PASS,4)if rows and min(int(q['n'])for q in rows)>=4 else None,'首尾不重叠完整窗口至少四个，主压均赢60%')
                for basis in ('events','fixed63'):
                    rows=pick(ex0,phase=ph,mode=u,ref=g,group=basis)
                    checkit(label+'-'+basis,allof(rows,lambda q:float(q['top1'])<=.3 and float(q['top3'])<=.6)if rows and min(int(q['positive'])for q in rows)>=5 else None,'至少5正段，最大和前三不超过30%和60%')
                def delay(q):
                    v=one(sc,key=g,cost=q['cost'],case='single',mode=u,phase=ph)
                    return float(q['multiple'])>float(v['multiple']) and float(q['calmar'])>float(v['calmar'])
                checkit(label+'-delay',allof(pick(sc,key=k,case='single',mode=u,phase=ph),delay),'延迟一期收益与Calmar均胜')
            checkit(u+'-heavy-'+g,allof(pick(union,key=k,n=6,phase='actual',mode=u),lambda q:int(q['heavyExceed'])<=int(one(union,key=g,n=6,phase='actual',mode=u,cost=q['cost'])['heavyExceed'])),'1.5倍固定本金六情景超过200%日期并集不增')
        checkit(u+'-eight',allof(pick(union,key=k,n=8,phase='actual',mode=u),lambda q:max(q['peak'],q['heavy'])<=line),'1.3倍综合、1.5倍固定本金八情景均不超过200%')
    for g in (B,D):
        for ph in ('actual','late'):
            rr=pick(controls0,ref=g,phase=ph)
            for n in (1,3):
                lab=['remove-'+g+'-'+c+str(n)for c in costs]
                checkit(g+'-'+ph+'-remove'+str(n),allof([v for v in rr if v['case']in lab],pos,4),'按主压成本分别撤去相对参照最佳或前三，终值与Calmar仍高')
            checkit(g+'-'+ph+'-near',sum(allof(pick(rr,case=i),lambda q:float(q['excessCM'])>1.e-10)for i in ['low','high'])/2>=.7,'新增机制强弱邻档双成本Calmar胜率至少70%')
        for meth in ('expand','roll','expandSafe','rollSafe'):
            checkit(g+'-'+meth,allof(pick(controls0,ref=g,phase='late',case=meth),lambda q:float(q['excessCM'])>1.e-10),'按时间重选后两成本Calmar均提高')
    for ph in ('actual','late','post','dual'):
        checkit('PBO-'+ph,float(one(tab['pbo'],scope='union',phase=ph,n=8)['pbo'])<=.20,'八块累计PBO至多20%')
        checkit('DSR-'+ph,allof(pick(tab['dsr'],phase=ph,key=k),lambda r:min(float(r['adjusted']),float(r['iid']))>=.95),'自相关修正与原DSR均达95%')
    checkit('family',None,'累计家族含事后诊断，前期中断无完整路径，不能认作独立样本。前瞻不作否决。')
    return rb.verdict({q['gate']:q['status']for q in tab['gates']})

def run():
    if sealed(audit200):return
    src=[previous,rev,stress,metrics,tests,check150,peak150,family150]
    assert all(sealed(p)for p in src)
    freeze(audit200,src,dict(retry='显式转原生整数写入JSON，复核与首次三个表格完全相同。',first=digest(home/'20-review200'/'failed_run.json'),review=version,description=scope,previousSelection=primary(),warning=1.,ceiling=line,clock='如常规各选项训练与后段所有日期均未越过200%，风险优先与普通重选在每折同序，复用已核验路径。'))
    try:
        tab=defaultdict(list)
        history=table(rev,'regular')
        for row in history:
            assert max(float(row['peak']),float(row['heavy']))<=1.5
            row.update(exceed=int(float(row['peak'])>line),heavyExceed=int(float(row['heavy'])>line),heavyAlert=int(row['heavyAlert']))
        selected200=oldLine.choose(history)
        assert selected200==primary(),'changed selection would require additional replay'
        csvout(audit200,'development',[dict(key=k,score=str(oldLine.score(history,k)),scoreWithWarnings=str(oldLine.score(history,k,True)))for k in keys])
        for name in ('pbo','dsr'):tab[name]=table(family150,name)
        for k in [*controls,selected(),primary()]:
            folder0=peak150 if k==primary()else stress
            for c in costs:
                for mode in ('raw','risk'):
                    data=[]
                    for sc in scenes:
                        r=pick(table(folder0,c+'-'+sc+'-'+k),mode=mode)
                        assert [v['day']for v in r]==list(dates[cut:-1])
                        data.append([[float(v['peak']),float(v['heavy'])]for v in r])
                    for n in (6,8):
                        for ph in ('actual','post','dual','late','native94'):
                            l,h=phases[ph]
                            a0=np.array(data[:n])[:,l-cut:h-cut]
                            maxDay=a0.max(0)
                            scene0,ix=np.unravel_index(np.argmax(a0[:,:,0]),a0[:,:,0].shape)
                            tab['union'].append(dict(key=k,cost=c,mode=mode,n=n,phase=ph,peak=max(maxDay[:,0]),day=dates[ix+l],scene=scenes[scene0],alert=sum(maxDay[:,0]>=1.),exceed=sum(maxDay[:,0]>line),heavy=max(maxDay[:,1]),heavyAlert=sum(maxDay[:,1]>=1.),heavyExceed=sum(maxDay[:,1]>line),warningDays='|'.join(dates[l+ii]for ii in np.flatnonzero(maxDay[:,0]>=1.))))
        before=table(previous,'union')
        changed=0
        for u in tab['union']:
            prev=one(before,**{col:u[col]for col in ('key','cost','mode','n','phase')})
            assert float(prev['peak'])==u['peak'] and float(prev['heavy'])==u['heavy']
            u['oldExceed']=int(prev['exceed']);u['oldHeavyExceed']=int(prev['heavyExceed'])
            changed+=abs(u['oldExceed']-u['exceed'])+abs(u['oldHeavyExceed']-u['heavyExceed'])
        result=review(tab)
        priorGates=table(previous,'gates')
        differences=sum(one(priorGates,gate=v['gate'])['status']!=v['status']for v in tab['gates'])
        for name in ('gates','union'):csvout(audit200,name,tab[name])
        for key0 in ('development','gates','union'):
            assert digest(audit200/(key0+'.csv'))==digest(home/'20-review200'/(key0+'.csv'))
        end(audit200,winner=selected200,changedOvers=int(changed),changedGates=int(differences),review=version,verdict=result,cap=line,warning=1.,production=False,qualified=result==rb.PASS)
    except Exception:fail(audit200);raise
if __name__=='__main__':run()
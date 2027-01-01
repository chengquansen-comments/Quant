"""MS215 independent threshold accounting and vetoes. No automatic promotion."""
from .z8_mub_base import *
from .z8_mub_rematch import extraKeys
firstAudit=auditB
auditB=home/'07b-audit'
def run():
    if sealed(auditB):return
    refs0=[planB,pressB,perfB,histB,checkB,familyB,walkB]
    assert all(sealed(p)for p in refs0)
    freeze(auditB,refs0,dict(first=digest(firstAudit/'failed_run.json'),correction='压力并集表按每类冲击分行存放，按8行各自峰值检查。首轮误读为分列，验收标准不动。',targets=focus,scope='按各项冻结底线独立验收。压力上限200%只改变压力项，100%预警不当超限。前瞻不作门槛。原记录没有失败原因时保留历史越线或证据不足标签。'))
    try:
        rows=[];final=[];summary=[];diffs=[]
        u=table(pressB,'union');s=table(pressB,'scenarios')
        h=table(perfB,'hype');m=table(perfB,'metrics');wins=table(perfB,'windows');conc=table(perfB,'concentration')
        ds=table(familyB,'dsr');pb=table(familyB,'pbo');checks=table(checkB,'checks')
        for k in focus:
            def gate(code,v,why):
                rows.append(dict(key=k,gate=code,status=rb.gate(v),rule=why))
            def allof(v,fn,n=2):
                return all(fn(q)for q in v)if len(v)==n else None
            def keep(v):
                return float(v['relative'])>=0 and float(v['excessCM'])>=0 and float(v['dd'])<=float(v['refDD'])
            def pos(v):
                return float(v['relative'])>0 and float(v['excessCM'])>0
            gate('match',allof(pick(table(planB,'fit'),mode='risk',key=k),lambda v:abs(float(v['gap']))<=.005),'前813期训练波动与正式同成本误差不超过0.5%')
            gate('pressure',len({(v['mode'],v['cost'],v['test']) for v in pick(u,key=k,phase='actual')})==8 and allof(pick(u,key=k,phase='actual'),lambda v:float(v['peak'])<=upper,8),'原与配平两成本，两档冲击、八种执行环境的峰值均不超过200%')
            gate('HYPE',allof(pick(h,key=k),lambda v:v['status']=='通过',4),'原与配平四格均不得落后，比较入篮后终值、共同收盘Calmar和日历回撤')
            targets=pick(m,key=k,mode='raw',phase='actual')
            gate('material',allof(targets,lambda v:float(v['cagr'])-float(v['refYear'])>=.20)or allof(targets,lambda v:float(v['refDD'])-float(v['dd'])>=.05),'原倍率双档年化增20个百分点或最大回撤减5个百分点')
            for mode in modes:
                for ph in ('actual','dual','post','late'):
                    label=ph+'-'+mode
                    z0=pick(m,key=k,phase=ph,mode=mode)
                    gate(label+'-base',allof(z0,keep),'终值、Calmar、日历回撤均不退')
                    if ph=='actual':gate(label+'-gain',allof(z0,lambda v:keep(v)and pos(v)and float(v['sortino'])>=float(v['refSort'])),'终值和Calmar严格增加，回撤与索提诺不退')
                    gate(label+'-delay',allof(pick(s,key=k,phase=ph,mode=mode,case='single'),lambda v:float(v['relative'])>0 and float(v['cmDelta'])>0),'同延迟一期后两成本终值与Calmar均胜')
                    for n in (126,252):
                        w=pick(wins,key=k,phase=ph,mode=mode,width=n)
                        gate(label+'-'+str(n),allof(w,lambda v:float(v['wins'])/int(v['n'])>=.6,4)if w and min(int(v['n'])for v in w)>=4 else None,'各对齐至少四个不重叠窗口，两档均胜60%')
                    for g in ('events','fixed63'):
                        q=pick(conc,key=k,phase=ph,mode=mode,group=g)
                        gate(label+'-'+g,allof(q,lambda v:float(v['top1'])<=.30 and float(v['top3'])<=.60) if q and min(int(v['positive'])for v in q)>=5 else None,'至少五个正段，最大不超30%，前三不超60%')
                    gate(label+'-omit',allof(pick(conc,key=k,phase=ph,mode=mode,group='events'),lambda v:float(v['removed'])>0),'静态去最大正段后累计仍胜')
            for length in (1,3):
                gate('remove'+str(length),allof([q for q in pick(checks,key=k,phase='actual')if q['case'].startswith('remove'+str(length))],pos,4),'两成本分别确定最有利区段，再按原时序完整重放，双成本终值和Calmar都胜')
            near=sum(allof(pick(checks,key=k,case=t,phase='actual'),pos) for t in ['low','high'])
            gate('neighbors',near/2>=.70,'0.8和1.2强度邻档按两成本均胜计，至少70%')
            for method in ('roll','expand'):gate(method,allof(pick(checks,key=k,phase='late',case=method),pos),'后487期按时间选择，累计与Calmar双胜')
            for ph in ('actual','dual','post','late'):
                gate(ph+'-PBO',float(one(pb,phase=ph,n=8)['pbo'])<=.2,'累计家族八块PBO不高于20%')
                gate(ph+'-DSR',allof(pick(ds,key=k,phase=ph),lambda v:min(float(v['iid']),float(v['adjusted']))>=.95),'原始和自相关修正DSR不低于95%')
            own=[q for q in rows if q['key']==k];result=rb.verdict({q['gate']:q['status']for q in own})
            final.append(dict(key=k,passed=sum(q['status']=='通过'for q in own),miss=sum(q['status']=='证据不足'for q in own),failed=sum(q['status']=='未通过'for q in own),verdict=result))
        extra0=table(walkB,'metrics')
        for v in table(histB,'inventory'):
            if v['reason']not in ('历史越线','原验收有压力失败项'):continue
            r=v.copy()
            if v['key'] in extraKeys:
                data=pick(extra0,key=v['key'],phase='post',mode='risk')
                ok=allof(data,lambda w:float(w['relative'])>=0 and float(w['ddDelta'])<=0 and float(w['cmDelta'])>=0)
                r['riskHype']='不足'if not allof(data,lambda w:w['match']=='True')else '通过'if ok else '未通过'
                r['both']='未通过'if '未通过'in [r['rawHype'],r['riskHype']]else '通过'if r['riskHype']==r['rawHype']=='通过'else '不足'
            summary.append(r)
        for mode in modes:
            for ph in ['actual','dual','post','late','native94']:
                for c in costs:
                    base=one(m,phase=ph,cost=c,key=T,mode=mode)
                    for k in [L,O]:
                        y=one(m,phase=ph,cost=c,key=k,mode=mode)
                        diffs.append(dict(key=k,ref=T,cost=c,mode=mode,phase=ph,relative=float(y['multiple'])/float(base['multiple'])-1.,cmDelta=float(y['calmar'])-float(base['calmar']),ddDelta=float(y['dd'])-float(base['dd'])))
        for key,rs in [('gates',rows),('verdict',final),('pool',summary),('components',diffs)]:csvout(auditB,key,rs)
        end(auditB,focus=final,history=len(summary),hype=[v['version']for v in summary if v['both']=='通过'],evidenceMissing=[v['version']for v in summary if v['both']=='不足'])
    except Exception:fail(auditB);raise
if __name__=='__main__':run()
"""Simplification and promotion are separate verdicts. No production actions."""
from .z8_mup_analysis import *
from .z8_mup_withdraw import out as parentC
focus=variants
def run():
    if sealed(auditC):return
    roots=[fitC,compatC,integrated,pressC,metricsC,testsC,familyC,parentC]
    assert all(sealed(r)for r in roots)
    freeze(auditC,roots,dict(targets=focus,primary='原倍率年化与日历回撤，保留正式与母版双对照，不以低档Calmar或单一阶段改善替换失败项。全部方案和对照八情景。等风险只调整加密。DSR计入历史六项中断，共1626次。'))
    try:
        rows=[];final=[];summary=[];diffs=[]
        u=table(pressC,'union');s=table(pressC,'scenarios')
        h=table(metricsC,'hype');allMetrics=table(metricsC,'metrics');m=pick(allMetrics,ref=B);wins=pick(table(metricsC,'windows'),ref=B);conc=pick(table(metricsC,'concentration'),ref=B)
        ds=table(familyC,'dsr');pb=table(familyC,'pbo');checks=table(testsC,'checks')
        assert all(int(item['trials'])==1626 for item in ds)
        csvout(auditC,'dsr',ds)
        for k in focus:
            def gate(code,v,why):
                rows.append(dict(key=k,gate=code,status=rb.gate(v),rule=why))
            def allof(v,fn,n=2):
                return all(fn(q)for q in v)if len(v)==n else None
            def keep(v):
                return float(v['relative'])>=0 and float(v['excessCM'])>=0 and float(v['dd'])<=float(v['refDD'])
            def pos(v):
                return float(v['relative'])>0 and float(v['excessCM'])>0
            gate('match',allof(pick(table(fitC,'fit'),key=k),lambda v:abs(float(v['gap']))<=.005),'前813期训练波动与正式同成本误差不超过0.5%')
            full=pick(u,key=k,phase='actual')
            safe=allof(full,lambda v:float(v['peak'])<=limit200,8)
            gate('pressure',safe,'原与配平主压两档冲击八种环境均不超过200%，部分环境有超限则直接否决')
            preserved=table(integrated,'pairs')
            for md in modes:
                gate('retain-'+md,allof(pick(preserved,key=k,ref=G,mode=md,phase='actual'),lambda t:t['preserved']=='True'),'相对MS254C两档年化少至多0.5点、日历回撤加深至多0.1点、共同Calmar保留99.5%')
                gate('strict-'+md,allof(pick(preserved,key=k,ref=G,mode=md,phase='actual'),lambda t:t['strict']=='True'),'另列年化、回撤和Calmar均不退的严格标准')
            gate('raw_priority',allof(pick(m,key=k,phase='actual',mode='raw'),lambda v:float(v['cagr'])>=float(v['refYear']) and float(v['dd'])<=float(v['refDD'])),'相对正式，原倍率两成本年化不降且回撤不增')
            gate('HYPE',allof(pick(h,key=k),lambda v:v['status']=='通过',4),'原与配平四格均不得落后，比较入篮后终值、共同收盘Calmar和日历回撤')
            if k==C:
                direct=table(parentC,'checks')
                for size in (1,3):
                    items=[v for v in direct if v['phase']=='actual'and v['case'].endswith(str(size))]
                    gate('parent-withdraw'+str(size),allof(items,pos,4),'撤去相对直接上轮最有利的执行区间后，双成本净终值与Calmar仍高于上轮。')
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
            gate('neighbors',near/2>=.70,'0.8和1.2额外步长邻档按两成本均胜计，至少70%')
            for method in ('roll','expand'):gate(method,allof(pick(checks,key=k,phase='late',case=method),pos),'后487期按时间选择，累计与Calmar双胜')
            for ph in ('actual','dual','post','late'):
                gate(ph+'-PBO',float(one(pb,phase=ph,n=8)['pbo'])<=.2,'累计家族八块PBO不高于20%')
                gate(ph+'-DSR',allof(pick(ds,key=k,phase=ph),lambda v:min(float(v['iid']),float(v['adjusted']))>=.95),'原始和自相关修正DSR不低于95%')
            own=[q for q in rows if q['key']==k];result=rb.verdict({q['gate']:q['status']for q in own})
            final.append(dict(key=k,passed=sum(q['status']=='通过'for q in own),miss=sum(q['status']=='证据不足'for q in own),failed=sum(q['status']=='未通过'for q in own),verdict=result))
        review=[]
        for k in variants:
            y=pick(table(integrated,'pairs'),key=k,ref=G,phase='actual')
            ok=lambda mode,field:len(pick(y,mode=mode))==2 and all(v[field]=='True'for v in pick(y,mode=mode))
            aligned=pick(table(integrated,'alignment'),key=k)
            yes=pick(h,key=k);rawOK=ok('raw','preserved')
            riskOK=ok('risk','preserved')
            hypeOK=len(yes)==4 and all(v['status']=='通过'for v in yes)
            review.append(dict(key=k,devLock=k in leadersC(),raw=rawOK,risk=riskOK,rawStrict=ok('raw','strict'),riskStrict=ok('risk','strict'),hype=hypeOK,identical=sum(v['exact']=='True'for v in aligned),keep=rawOK and riskOK and hypeOK,rankStatus=next(v['verdict']for v in final if v['key']==k)))
        csvout(auditC,'retention',review)
        for name,v in [('gates',rows),('verdict',final)]:csvout(auditC,name,v)
        end(auditC,leaders=leadersC(),review=final,promotable=[q['key']for q in final if q['verdict']==rb.PASS])
    except Exception:fail(auditC);raise
if __name__=='__main__':run()

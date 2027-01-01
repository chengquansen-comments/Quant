"""Simplification and promotion are separate verdicts. No production actions."""
from .z8_mur_analysis import *
from .z8_mur_withdraw import out as motherC
focus=variants
def run():
    if sealed(auditC):return
    roots=[fitC,parityC,integrated,pressC,metricsC,testsC,familyC,motherC]
    assert all(sealed(r)for r in roots)
    freeze(auditC,roots,dict(targets=focus,primary='原倍率年化与日历回撤，保留正式与母版双对照，不以低档Calmar或单一阶段改善替换失败项。全部方案和对照八情景。等风险只调整加密。DSR计入历史六项中断，共1659次。'))
    try:
        rows=[];final=[];summary=[];diffs=[]
        u=table(pressC,'union');s=table(pressC,'scenarios')
        h=table(metricsC,'hype');allMetrics=table(metricsC,'metrics');m=pick(allMetrics,ref=B);wins=pick(table(metricsC,'windows'),ref=B);conc=pick(table(metricsC,'concentration'),ref=B)
        ds=table(familyC,'dsr');pb=table(familyC,'pbo');checks=table(testsC,'checks')
        assert all(int(item['trials'])==1659 for item in ds)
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
                gate('strict-mother-'+md,allof(pick(preserved,key=k,ref=G,mode=md,phase='actual'),lambda x:x['preserved']=='True'),'对MS275E逐档年化不降、日历回撤不加深')
                gate('hype-mother-'+md,allof(pick(allMetrics,key=k,ref=G,mode=md,phase='post'),keep),'有HYPE相对MS275E逐档不退')
            gate('raw_priority',allof(pick(m,key=k,phase='actual',mode='raw'),lambda v:float(v['cagr'])>=float(v['refYear']) and float(v['dd'])<=float(v['refDD'])),'相对正式，原倍率两成本年化不降且回撤不增')
            gate('HYPE',allof(pick(h,key=k),lambda v:v['status']=='通过',4),'原与配平四格均不得落后，比较入篮后终值、共同收盘Calmar和日历回撤')
            parentTest=table(motherC,'checks')
            for count in (1,3):
                sub=[q for q in pick(parentTest,phase='actual',key=k)if q['case'].endswith(str(count))]
                gate('mother-remove'+str(count),allof(sub,pos,4),'对母版单独撤最佳和前三正段，要求两成本净终值与共同Calmar仍占优')
            for mode in modes:
                gate('parent-gain-'+mode,allof(pick(allMetrics,key=k,ref=G,mode=mode,phase='actual'),lambda t:pos(t)and keep(t)),'主窗相对研究母版的净终值与Calmar上升，日历回撤不深')
                def better(q):
                    b0=one(s,mode=mode,cost=q['cost'],phase='actual',key=G,case='single')
                    return float(q['multiple'])>float(b0['multiple'])and float(q['calmar'])>float(b0['calmar'])
                gate('parent-delay-'+mode,allof(pick(s,phase='actual',case='single',mode=mode,key=k),better),'延迟一期，同窗母版对照仍有效')
                if k==L0:
                    for ref0 in dict.fromkeys([F,leadersC()[0]]):
                        gate('lean-'+mode+'-'+ref0,allof(pick(preserved,key=k,ref=ref0,mode=mode,phase='actual'),lambda r:r['strict']=='True'),'年化、回撤与共同Calmar相对联合及开发代表均不退')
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
            motherPost=pick(allMetrics,key=k,ref=G,phase='post')
            momOK=len(motherPost)==4 and all(keep(v)for v in motherPost)
            eth=pick(allMetrics,key=k,ref=B,phase='actual')
            official=all(float(v['cagr'])>=float(v['refYear']) and float(v['dd'])<=float(v['refDD'])for v in eth)
            count=sum(v['exact']=='True'for v in aligned)
            review.append(dict(key=k,devLock=k==leadersC()[0],raw=rawOK,risk=riskOK,hype=hypeOK,motherHype=momOK,strictOfficial=official,identical=count,keep=rawOK and riskOK and hypeOK and momOK,rankStatus=next(v['verdict']for v in final if v['key']==k)))
        csvout(auditC,'retention',review)
        for name,v in [('gates',rows),('verdict',final)]:csvout(auditC,name,v)
        end(auditC,leaders=leadersC(),review=final,promotable=[q['key']for q in final if q['verdict']==rb.PASS])
    except Exception:fail(auditC);raise
if __name__=='__main__':run()

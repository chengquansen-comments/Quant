"""All thresholds, including strict native HYPE implementation without a tolerance override."""
from .z8_muo_analysis import *
from .z8_muo_withdraw import out as parentC
from .z8_muo_bridge_r1 import bridgeC
from math import comb
def fish(x,n,y,m):
    def term(i):return comb(n,i)*comb(m,y+x-i)
    return min(1.,sum(term(i)for i in range(max(0,x+y-m),min(n,x+y)+1)if term(i)<=term(x))/comb(n+m,x+y))
focus=variants
def run():
    if sealed(auditC):return
    roots=[fitC,integrated,pressC,metricsC,testsC,familyC,parentC,bridgeC,attrC]
    assert all(sealed(r)for r in roots)
    freeze(auditC,roots,dict(targets=focus,primary='原倍率年化与日历回撤，保留正式与母版双对照，不以低档Calmar或单一阶段改善替换失败项。全部方案和对照八情景。等风险只调整加密。DSR计入历史六项中断，共1611次。'))
    try:
        rows=[];final=[];summary=[];diffs=[]
        u=table(pressC,'union');s=table(pressC,'scenarios')
        h=table(metricsC,'hype');allMetrics=table(metricsC,'metrics');m=pick(allMetrics,ref=B);wins=pick(table(metricsC,'windows'),ref=B);conc=pick(table(metricsC,'concentration'),ref=B)
        ds=table(familyC,'dsr');pb=table(familyC,'pbo');checks=table(testsC,'checks')
        assert all(int(item['trials'])==1611 for item in ds)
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
            gate('vs254C',allof(pick(allMetrics,key=k,phase='actual',ref=G,mode='raw'),keep),'原倍率对254C终值、Calmar和回撤不退')
            if k==K:
                for g0 in dict.fromkeys((H,leadersC()[0])):
                    gate('lean-'+g0,allof(pick(table(integrated,'pairs'),key=k,ref=g0,phase='actual',mode='raw'),lambda r:r['preserved']=='True'),'对该参照双成本保留年化、日历最大回撤和99.5%共同Calmar')
            gate('raw_priority',allof(pick(m,key=k,phase='actual',mode='raw'),lambda v:float(v['cagr'])>=float(v['refYear']) and float(v['dd'])<=float(v['refDD'])),'相对正式，原倍率两成本年化不降且回撤不增')
            gate('HYPE',allof(pick(h,key=k),lambda v:v['status']=='通过',4),'原与配平四格均不得落后，比较入篮后终值、共同收盘Calmar和日历回撤')
            peaks=table(integrated,'peaks')
            against=table(parentC,'checks')
            if k in (F,H,K):
                for g0 in (T,M):
                    for md in modes:
                        pair=pick(allMetrics,key=k,ref=g0,mode=md,phase='actual')
                        gate('second-'+md+'-'+g0,allof(pair,lambda t:pos(t)and keep(t)),'第二档相对单档及机械对照，主窗双成本增值、Calmar提高且日历回撤不增加')
                        gate('second-post-'+md+'-'+g0,allof(pick(allMetrics,key=k,ref=g0,mode=md,phase='post'),keep),'有币段相对该参照不退')
                        def survive(v):
                            q=one(s,key=g0,cost=v['cost'],phase='actual',mode=md,case='single')
                            return float(v['multiple'])>float(q['multiple'])and float(v['calmar'])>float(q['calmar'])
                        gate('second-lag-'+md+'-'+g0,allof(pick(s,key=k,phase='actual',mode=md,case='single'),survive),'同延迟一期仍有第二档净增和Calmar增益')
                if k==F:
                    for g0 in (T,M):
                        for n in (1,3):
                            group=[q for q in pick(against,phase='actual',ref=g0)if q['case']in ('main'+str(n),'stress'+str(n))]
                            gate('withdraw-'+g0+'-'+str(n),allof(group,pos,4),'撤去对参照的最佳或前三贡献段后，双成本终值及Calmar仍优')
            if k==H:
                count=sum(int(q['extension'])for q in pick(table(integrated,'coverage'),key=k,phase='actual',mode='raw'))
                gate('extension',True if count else None,'扩张延续必须有执行覆盖。缺失则证据不足。')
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
        direct=[];landmarks=[];contrasts=[]
        for md in modes:
            for c in costs:
                for sc in scenes:
                    for ref0 in (T,M):
                        for ph in ('actual','dual','post','late'):
                            q0=dict(cost=c,mode=md,phase=ph,case=sc)
                            x,y=[one(s,key=j0,**q0)for j0 in [F,ref0]]
                            direct.append(dict(**q0,ref=ref0,relative=float(x['multiple'])/float(y['multiple'])-1,dYear=float(x['cagr'])-float(y['cagr']),dDD=float(x['dd'])-float(y['dd']),dCM=float(x['calmar'])-float(y['calmar'])))
                for which in ['signal','second']:
                    for step in [2,3]:
                        choices=pick(table(integrated,'landmark'),mode=md,cost=c,key=F,phase='actual',filter=which,step=step)
                        def count(r,f):return int(one(choices,positive=r)[f])
                        x,n,y,mm=[count(r,f)for r in (1,0) for f in ('expand','n')]
                        landmarks.append(dict(mode=md,cost=c,filter=which,step=step,yesExpand=x,yes=n,noExpand=y,no=mm,p=fish(x,n,y,mm)))
                a0=book(c,F,md);a1=book(c,H,md)
                for field in ('nav','cal','goal','order','rows','core'):
                    contrasts.append(dict(cost=c,mode=md,field=field,gap=np.max(abs(a0[field]-a1[field]))))
        csvout(auditC,'direct',direct);csvout(auditC,'detection',landmarks);csvout(auditC,'duplication',contrasts)
        for name,v in [('gates',rows),('verdict',final)]:csvout(auditC,name,v)
        end(auditC,leaders=leadersC(),review=final,promotable=[q['key']for q in final if q['verdict']==rb.PASS])
    except Exception:fail(auditC);raise
if __name__=='__main__':run()

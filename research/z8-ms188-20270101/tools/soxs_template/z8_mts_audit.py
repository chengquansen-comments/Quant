"""MS187. No production registration. Concentration, execution and search audit."""
import sys
sys.setrecursionlimit(4500)
from .z8_mts_metrics import *
import sys
sys.setrecursionlimit(4500)
from .z8_mts_test import nearM
def neighborpath(c,k):
    name=only(table(checksN,'test-'+c),case=k,phase='full')['path']
    return pathM(c,name)if name==B or name in trials else load(checksN/(c+'-'+name+'.npz'))
def scores(tab):
    base={c:[]for c in costs}
    for group in ['MS','BZW']:
        x=load(panel/f'{group}.npz')
        for c in costs:base[c].append(x[c])
    names=[*roster,*keys4,'157L','157H',gkey,*neighbors,*priorM.trials,*priorM.nearM,*priorN.trials,*priorN.nearM,*prevO.trials,*prevO.nearM,*prevP.trials,*prevP.nearM,*familyQ.trials,*familyQ.nearM,*familyR.variantsR(),*familyR.nearM,*variantsR(),*nearM]
    current=set(variantsR())
    loc={c:np.stack([ret(neighborpath(c,k) if k in nearM else pathM(c,k) if k in current else familyR.neighborpath(c,k) if k in familyR.nearM else familyR.pathM(c,k) if k in familyR.variantsR() else familyQ.neighborpath(c,k) if k in familyQ.nearM else familyQ.pathM(c,k) if k in familyQ.trials else prevP.neighborpath(c,k)if k in prevP.nearM else prevP.pathM(c,k)if k in prevP.trials else prevO.neighborpath(c,k)if k in prevO.nearM else prevO.pathM(c,k)if k in prevO.trials else priorN.neighborpath(c,k) if k in priorN.nearM else priorN.pathM(c,k)if k in priorN.trials else priorM.neighborpath(c,k) if k in priorM.nearM else priorM.pathM(c,k) if k in priorM.trials else load(file(neighbor,c,k,'raw')) if k in neighbors else priorAuditK.candidate(c,k))for k in names],1)for c in costs}
    for c in costs:
        old=base124.new+list(D0.variants())
        base[c].append(np.stack([ret(baseAudit.data(c,t))for t in old],1))
        old=parentRun.new+list(E0.variants())
        base[c].append(np.stack([ret(parentRun.data(c,t))for t in old],1))
        old=list(F.bench)+F.new+list(F.variants())
        base[c].append(np.stack([ret(F.data(c,t))for t in old],1))
        base[c].append(ret(load(prefixcheck/f'{c}-135P.npz'))[:,None])
        base[c].append(np.stack([ret(oldfamily.get_i(c,k))for k in [*family.choices,'143L','143H']],1))
        older=[*lastReview.trialsJ,*lastReview.neighbor(),'152-flat','152-lag']
        base[c].append(np.stack([ret(lastReview.get_j(c,k))for k in older],1))
        paths0=[ce.c0,*([ce.c1]*4),ce.rootCE/'01b-reentry-only']
        base[c].append(np.stack([ret(load(p/f'{c}-CE0{i}-normal.npz')) for i,p in enumerate(paths0)],1))
    priorLabels=[u+str(i)for u,n in [('oldMS',419),('oldBZ',130),('prevMS',12),('loopE',12),('loopF',21),('postHocP',1),('MS140_',8),('MS144_',9),('CE',6)]for i in range(n)]
    own=[B,P,*trials,*nearM]
    for scope,x,labels,num in [('local',{c:loc[c][:,[names.index(k)for k in own]]for c in costs},own,len(own)),('union',{c:np.column_stack([loc[c],*base[c]])for c in costs},names+priorLabels,736+len(current)+2)]:
        assert len(labels)==x['main'].shape[1] and len(set(labels))==len(labels)
        for ph in ['full','pre','post','late']:
            l,r=spans[ph];seen={};unique=[];indices=[]
            for i,k in enumerate(labels):
                code=b''.join(np.rint(x[c][l:r,i]*1.e10).astype('i8').tobytes()for c in costs)
                if code not in seen:seen[code]=len(unique);unique.append(i)
                indices.append(seen[code])
                tab['family'].append(dict(scope=scope,phase=ph,key=k,representative=labels[unique[indices[-1]]]))
            work={c:x[c][l:r,unique]for c in costs}
            for n in (6,8):
                p=z.rb.audit.pbo(work,n,[labels[t]for t in unique])
                tab['pbo'].append(dict(scope=scope,phase=ph,blocks=n,total=num,unique=len(unique),pbo=p['pbo'],ties=sum(q['rank_fraction']==.5 for q in p['splits'])))
                for row in p['splits']:tab['splits'].append(dict(scope=scope,phase=ph,blocks=n,**row))
            for k in own:
                for c in costs:
                    v=z.rb.dsr(work[c],indices[labels.index(k)],num+2)
                    if v:tab['dsr'].append(dict(cost=c,phase=ph,key=k,scope=scope,**v))




def joint(t):
    for c in costs:
        data=table(pressureN,'daily-'+c)
        for scope,group in [('standard',stages),('all',priority)]:
            for key in [B,P,subject()]:
                for use in ['raw','risk']:
                    rows=[r for r in data if r['case']in group and r['key']==key and r['series']==use]
                    assert len(rows)==len(group)*1300
                    for ph in ['full','pre','post','late']:
                        l,r=segments[ph]
                        rr=[q for q in rows if dates[l]<=q['day']<dates[r]]
                        worst=max(rr,key=lambda r:float(r['pressure']))
                        def hits(col):return sorted(set(q['day']for q in rr if float(q[col])>=1.))
                        v,w=hits('pressure'),hits('heavy')
                        t['union'].append(dict(cost=c,key=key,series=use,phase=ph,scope=scope,peak=worst['pressure'],case=worst['case'],date=worst['day'],hits=len(v),heavy=len(w),breaches='|'.join(v),extreme='|'.join(w)))
def gates(t):
    k=subject()
    def test(lab,v,rule):
        t['gates'].append(dict(key=k,item=lab,status=rb.gate(v),rule=rule))
    def main2(rows,fn):
        return all(fn(q) for q in rows)if len(rows)==2 else None
    val=both(checksN,'test')
    test('match',main2([fit(c,k)for c in costs],lambda r:r['matched']=='1'),'事前两档净收益波动误差不超过0.5%')
    for use in ['raw','risk']:
        for ph in ['full','late','pre','post']:
            rows=pick(table(evidence,'metrics'),key=k,phase=ph,series=use,ref=B if use=='raw'else'ref-'+k)
            test(use+'-'+ph,main2(rows,lambda r: num(r,'relative')>=-1.e-10 and num(r,'excessCM')>1.e-10 and num(r,'dd')<=num(r,'refDD')+1.e-10 and num(r,'sortino')>=num(r,'refSortino')-1.e-10),'年化与索提诺不降，回撤不升，双成本 Calmar 提高')
            if use=='raw'and ph=='full':
                test('material',all(num(q,'cagr')-num(q,'refCAGR')>=.20 for q in rows)or all(num(q,'refDD')-num(q,'dd')>=.05 for q in rows),'原年化双档增加20点或回撤降低5点')
        for ph in ['full','pre','post']:
            for w in [126,252]:
                rows=pick(table(evidence,'windows'),key=k,phase=ph,series=use,ref=B if use=='raw'else'ref-'+k,width=str(w))
                test(use+'-'+ph+'-'+str(w),all(q['status']==rb.PASS for q in rows)if len(rows)==4 and min(int(q['count']) for q in rows)>=4 else None,'首尾双档各至少四窗且胜率不低于60%')
        for basis in ['events','fixed']:
            rows=pick(table(evidence,'concentration'),key=k,series=use,ref=B if use=='raw'else'ref-'+k,basis=basis)
            test(use+'-'+basis,main2(rows,lambda q:num(q,'top1')<=.30 and num(q,'top3')<=.60) if len(rows)==2 and min(int(r['positive'])for r in rows)>=5 else None,'正段至少五个，最大和前三占比不超过30%和60%')
        rows=pick(both(pressureN,'scenes'),key=k,series=use,case='single',phase='full')
        test(use+'-delay',main2(rows,lambda q:num(q,'relative')>0 and num(q,'excessCM')>0),'同延迟一期双档终值、Calmar 均提高')
        for scope in ['standard','all']:
            rows=pick(t['union'],key=k,series=use,scope=scope,phase='full')
            test(use+'-'+scope+'-pressure',main2(rows,lambda q:q['hits']==0),'1.3 倍无缺口')
            if scope=='standard':
                test(use+'-heavy',main2(rows,lambda q:q['heavy']<=only(t['union'],key=B,cost=q['cost'],series=use,scope=scope,phase='full')['heavy']),'1.5 倍固定本金六项日期并集不高于同条件正式版')
        for mode in ['slow','half3','stuck']:
            r=pick(both(pressureN,'scenes'),key=k,case=mode,phase='full',series=use)
            test(use+'-'+mode,main2(r,lambda q:num(q,'relative')>=0. and num(q,'vs168')>=0. and num(q,'excessCM')>0 and num(q,'calmar')>num(q,'cm168')),'同一场景年化不降、两成本 Calmar 同时优于两个对照')
    for ph in ['full','pre','post','late']:
        test('PBO-'+ph,only(t['pbo'],scope='union',phase=ph,blocks=8)['pbo']<=.2,'八块累计族 PBO 不高于20%')
    test('DSR',main2(pick(t['dsr'],key=k,phase='full',scope='union'),lambda r:min(r['iid'],r['adjusted'])>=.95),'双档及自相关修正 DSR 均至少95%')
    v=pick(val,typ='neighbor',phase='full')
    test('neighbor',all(num(d,'excessCM')>0 for d in v)if len(v)==4 else None,'两个邻档双成本 Calmar 胜出')
    for n in (1,3):
        rs=[r for r in pick(val,typ='best',phase='full')if r['case'].endswith(str(n))]
        test('withdraw-'+str(n),all(num(q,'relative')>0 and num(q,'excessCM')>0 for q in rs)if len(rs)==4 else None,'两档各选贡献段交叉撤回，要求终值及 Calmar 同时胜出')
    for method in ['expand','roll']:
        test(method,main2(pick(val,case=method,phase='walk'),lambda q:num(q,'excessCM')>0),'按时间重选，双档 Calmar 均高于正式版')
    for ph in ['full','pre','post','late']:
        r=pick(table(evidence,'metrics'),key=k,phase=ph,series='risk',ref=P)
        test('parent-'+ph,main2(r,lambda q:num(q,'excessCM')>0 and num(q,'relative')>=0 and num(q,'dd')<=num(q,'refDD')+1.e-10),'同标尺配平后相对 MS168C 双档 Calmar 改善、终值不降和回撤不升')
    for n in (1,3):
        r=[q for q in pick(val,typ='parent',phase='full')if q['case'].endswith(str(n))]
        test('parent-withdraw-'+str(n),all(num(q,'relative')>0 and num(q,'excessCM')>0 for q in r)if len(r)==4 else None,'撤相对 MS168C 最佳及前三，双档超过母版')
    parent=next(j for j in anchors if spec(j).mode==spec(k).mode)
    for which in ['full','pre','post','late']:
        rs=pick(table(evidence,'same'),key=k,phase=which,series='risk')
        test('same-'+which,main2(rs,lambda r:num(r,'relative')>=0 and num(r,'excessCM')>0 and num(r,'dd')<=num(r,'refDD')+1.e-10),'相同审批结构下对原25%母版双成本改善且收益回撤不劣')
    for n in (1,3):
        r=[q for q in pick(val,typ='same',phase='full')if q['case'].endswith(str(n))]
        test('same-withdraw-'+str(n),all(num(q,'relative')>0 and num(q,'excessCM')>0 for q in r)if len(r)==4 else None,'相对同结构25%撤最佳及前三后终值及Calmar双胜')
    test('family-integrity',None,'前序家族有两项未完尝试，未生成完整经济路径的尝试不虚构收益，家族指标仅作诊断')
    return rb.verdict({r['item']:r['status']for r in t['gates']})
parentsN=[planN,*rounds,evidence,pressureN,checksN]
def run():
    if check(auditN):return
    assert all(check(d)for d in parentsN)
    freeze(auditN,'187-audit',parentsN+[familyR.auditN],dict(selected=subject(),registration=digest(appointed.REC),total=738+len(variantsR()),dsrTrials=740+len(variantsR()),rule='736条历史同窗家族加本轮全部新路径及两档扰动，按两成本净收益去重。旧记录不覆写。只对训练胜出者验证，见历史后不另选。'))
    try:
        t=defaultdict(list)
        scores(t);joint(t);v=gates(t)
        for name,rr in t.items():save(auditN,name,rr)
        end(auditN,'过拟合、时序与极端压力单列。',selected=subject(),qualified=bool(v==rb.PASS),verdict=v,ordersEnabled=False,promoted=False,forwardGate=False,nominalGate=False)
    except Exception as e:failed(auditN,e);raise
if __name__=='__main__':run()
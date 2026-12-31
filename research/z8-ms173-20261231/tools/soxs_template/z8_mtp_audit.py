"""MS176. No production registration. Concentration, execution and search audit."""
from .z8_mtp_metrics import *
from .z8_mtp_controls import refStress
from .z8_mtp_events import nearM
def neighborpath(c,k):
    name=only(table(tests,'test-'+c),case=k,phase='full')['path']
    return pathM(c,name)if name in ctrl or name in trials else load(tests/(c+'-'+name+'.npz'))
def scores(tab):
    base={c:[]for c in costs}
    for group in ['MS','BZW']:
        x=load(panel/f'{group}.npz')
        for c in costs:base[c].append(x[c])
    names=[*roster,*keys4,'157L','157H',gkey,*neighbors,*priorM.trials,*priorM.nearM,*priorN.trials,*priorN.nearM,*prev.trials,*prev.nearM,*trials,*nearM]
    loc={c:np.stack([ret(neighborpath(c,k) if k in nearM else pathM(c,k) if k in trials else prev.neighborpath(c,k) if k in prev.nearM else prev.pathM(c,k)if k in prev.trials else priorN.neighborpath(c,k) if k in priorN.nearM else priorN.pathM(c,k)if k in priorN.trials else priorM.neighborpath(c,k) if k in priorM.nearM else priorM.pathM(c,k) if k in priorM.trials else load(file(neighbor,c,k,'raw')) if k in neighbors else priorAuditK.candidate(c,k))for k in names],1)for c in costs}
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
    for scope,x,labels,num in [('local',{c:loc[c][:,[names.index(k)for k in own]]for c in costs},own,len(own)),('union',{c:np.column_stack([loc[c],*base[c]])for c in costs},names+priorLabels,699)]:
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
                    extra=z.rb.dsr(work[c],indices[labels.index(k)],num+2+28)
                    if v:tab['dsr'].append(dict(cost=c,phase=ph,key=k,scope=scope,extra=extra['adjusted']if extra else '',**v))





def joint(t):
    t['union']=both(stressdir,'union')
    for row in t['union']:
        row['hits']=int(row['hits']);row['heavy']=int(row['heavy']);row['scope']='standard'
def gates(t):
    k=subject()
    def test(lab,v,rule):
        t['gates'].append(dict(key=k,item=lab,status=rb.gate(v),rule=rule))
    def main2(rows,fn):
        return all(fn(q) for q in rows)if len(rows)==2 else None
    val=both(tests,'test')
    test('match',main2([fitted(c,k)for c in costs],lambda r:r['matched']=='1'),'事前两档净收益波动误差不超过0.5%')
    for use in ['raw','risk']:
        for ph in ['full','late','pre','post']:
            rows=pick(table(evidence,'metrics'),key=k,phase=ph,series=use,ref=B)
            test(use+'-'+ph,main2(rows,lambda r: num(r,'relative')>=-1.e-10 and num(r,'excessCM')>1.e-10 and num(r,'dd')<=num(r,'refDD')+1.e-10 and num(r,'sortino')>=num(r,'refSortino')-1.e-10),'年化与索提诺不降，回撤不升，双成本 Calmar 提高')
            if use=='raw'and ph=='full':
                test('material',all(num(q,'cagr')-num(q,'refCAGR')>=.20 for q in rows)or all(num(q,'refDD')-num(q,'dd')>=.05 for q in rows),'原年化双档增加20点或回撤降低5点')
        for ph in ['full','pre','post']:
            for w in [126,252]:
                rows=pick(table(evidence,'windows'),key=k,phase=ph,series=use,ref=B,width=str(w))
                test(use+'-'+ph+'-'+str(w),all(q['status']==rb.PASS for q in rows)if len(rows)==4 and min(int(q['count']) for q in rows)>=4 else None,'首尾双档各至少四窗且胜率不低于60%')
        for basis in ['events','fixed']:
            rows=pick(table(evidence,'concentration'),key=k,series=use,ref=B,basis=basis)
            test(use+'-'+basis,main2(rows,lambda q:num(q,'top1')<=.30 and num(q,'top3')<=.60) if len(rows)==2 and min(int(r['positive'])for r in rows)>=5 else None,'正段至少五个，最大和前三占比不超过30%和60%')
        rows=pick(both(stressdir,'scenes'),key=k,series=use,case='single',phase='full')
        test(use+'-delay',main2(rows,lambda q:num(q,'relative')>0 and num(q,'excessCM')>0),'同延迟一期双档终值、Calmar 均提高')
        for scope in ['standard']:
            rows=pick(t['union'],key=k,series=use,scope=scope,phase='full')
            test(use+'-'+scope+'-pressure',main2(rows,lambda q:q['hits']==0),'1.3 倍无缺口')
            if scope=='standard':
                test(use+'-heavy',main2(rows,lambda q:q['heavy']<=only(t['union'],key=B,cost=q['cost'],series=use,scope=scope,phase='full')['heavy']),'1.5 倍固定本金六项日期并集不高于同条件正式版')
    for ph in ['full','pre','post','late']:
        test('PBO-'+ph,only(t['pbo'],scope='union',phase=ph,blocks=8)['pbo']<=.2,'八块累计族 PBO 不高于20%')
    test('DSR',main2(pick(t['dsr'],key=k,phase='full',scope='union'),lambda r:min(r['iid'],r['adjusted'])>=.95),'双档及自相关修正 DSR 均至少95%')
    v=pick(val,typ='neighbor',phase='full')
    test('neighbor',all(num(d,'excessCM')>0 for d in v)if len(v)==4 else None,'两个邻档双成本 Calmar 胜出')
    for n in (1,3):
        rs=[r for r in pick(val,typ='best',phase='full')if r['case'].endswith(str(n))]
        test('withdraw-'+str(n),all(num(q,'relative')>0 and num(q,'excessCM')>0 for q in rs)if len(rs)==4 else None,'两档各选贡献段交叉撤回，要求终值及 Calmar 同时胜出')

    o=both(walk,'metrics')
    for method in ['expand','roll']:
        for typ in ['raw','risk']:
            d=pick(o,scheme=method,method='nested',phase='walk',series=typ)
            test(method+'-'+typ,main2(d,lambda q:num(q,'excessCM')>0 and num(q,'calmar')>num(q,'parentCM')),'外层连续验证的主压 Calmar 高于两参照')
            test(method+'-'+typ+'-stress',main2(d,lambda q:num(q,'hits')==0),'时序验证没有新增资金缺口，按所选方案实际路径检验')
        r=pick(o,scheme=method,method='nested',phase='walk',series='risk')
        test(method+'-fit',main2(r,lambda q:num(q,'matched')==5),'全部外层决策通过当期训练风险误差要求')
    for ph in ['full','pre','post','late']:
        r=pick(table(evidence,'metrics'),key=k,phase=ph,series='risk',ref=P)
        test('parent-'+ph,main2(r,lambda q:num(q,'excessCM')>0 and num(q,'relative')>=0 and num(q,'dd')<=num(q,'refDD')+1.e-10),'同标尺配平后相对 MS168C 双档 Calmar 改善、终值不降和回撤不升')
    for n in (1,3):
        r=[q for q in pick(val,typ='parent',phase='full')if q['case'].endswith(str(n))]
        test('parent-withdraw-'+str(n),all(num(q,'relative')>0 and num(q,'excessCM')>0 for q in r)if len(r)==4 else None,'撤相对 MS168C 最佳及前三，双档超过母版')
    test('family-integrity',None,'沿用历史家族中的两个未完成项目，不能将历史家族诊断记为独立证据')
    return rb.verdict({r['item']:r['status']for r in t['gates']})

parentsP=[plan,grid,lock,refStress,walk,stressdir,tests,evidence]
def run():
    if check(audit):return
    assert all(check(d)for d in parentsP)
    freeze(audit,'176-audit',parentsP+[prev.auditN],dict(selected=subject(),total=699,dsrFull=729,previous=684,
          logic='原家族684条完整路径，加13条新经济路径和2个邻档。另列28个非原倍率校准路径并保留历史两个未形成可比路径的校正，PBO按原倍率静态候选计算，不冒充对全部嵌套过程的概率估计。五种选法只据外层评价。'))
    try:
        t=defaultdict(list)
        scores(t);joint(t);v=gates(t)
        for name,rows in t.items():save(audit,name,rows)
        end(audit,'锁定的嵌套主线一次复核，外层不重新选冠军。',selected=subject(),qualified=bool(v==rb.PASS),verdict=v,promoted=False,forwardGate=False,nominalGate=False)
    except Exception as e:failed(audit,e);raise
if __name__=='__main__':run()

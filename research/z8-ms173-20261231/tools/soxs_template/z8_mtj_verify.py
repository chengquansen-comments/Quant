"""Final round: audit the search family and independently check all nine preceding experiments."""
from .z8_mtj_replay import *
from .z8_mtj_periods import pairpaths
from .z8_mtj_blocks_r1 import blocksdir as blocks_ok
from .z8_mtj_run_r1 import controls as comparatorKeys
from .z8_mtf_audit_r1 import ret,panel,prefixcheck
from . import z8_mti_cohort as oldfamily
def get_j(c,k):
    if k in arms:return regular(c,k)
    if k in neighbor():return regular(c,k,neardir)
    if k in ('152-flat','152-lag'):return regular(c,k,placebo)
    return source(c,k)
def scores(tab):
    base={c:[]for c in costs}
    for group in ['MS','BZW']:
        x=load(panel/f'{group}.npz')
        for c in costs:base[c].append(x[c])
    names=[*comparatorKeys,*trialsJ,*neighbor(),'152-flat','152-lag']
    loc={c:np.stack([ret(get_j(c,k))for k in names],1)for c in costs}
    for c in costs:
        old=base124.new+list(D0.variants())
        base[c].append(np.stack([ret(baseAudit.data(c,t))for t in old],1))
        old=parentRun.new+list(E0.variants())
        base[c].append(np.stack([ret(parentRun.data(c,t))for t in old],1))
        old=list(F.bench)+F.new+list(F.variants())
        base[c].append(np.stack([ret(F.data(c,t))for t in old],1))
        base[c].append(ret(load(prefixcheck/f'{c}-135P.npz'))[:,None])
        base[c].append(np.stack([ret(oldfamily.get_i(c,k))for k in [*family.choices,'143L','143H']],1))
        paths0=[ce.c0,*([ce.c1]*4),ce.rootCE/'01b-reentry-only']
        base[c].append(np.stack([ret(load(p/f'{c}-CE0{i}-normal.npz')) for i,p in enumerate(paths0)],1))
    priorLabels=[u+str(i)for u,n in [('oldMS',419),('oldBZ',130),('prevMS',12),('loopE',12),('loopF',21),('postHocP',1),('MS140_',8),('CE',6)]for i in range(n)]
    for scope,x,labels,num in [('local',loc,names,len(names)),('union',{c:np.column_stack([loc[c],*base[c]])for c in costs},names+priorLabels,644)]:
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
            for k in names:
                for c in costs:
                    v=z.rb.dsr(work[c],indices[labels.index(k)],num)
                    if v:tab['dsr'].append(dict(cost=c,phase=ph,key=k,scope=scope,**v))

def verify_path(t,c,k,sc,series,x):
    px=x['snapshots'];auth=x['approval'];target=x['rights'][:,7:14];prior=x['rights'][:,:7]
    assert np.all(px[:,1,:]>0)
    np.testing.assert_allclose(px[:,0]*px[:,1],auth[:,31:38],atol=1.e-9)
    np.testing.assert_array_equal(prior[1:],target[:-1])
    np.testing.assert_allclose(x['budget'][:,0],auth[:,0],atol=1.e-9)
    np.testing.assert_allclose(x['fee'].sum(1),x['book'][:,16],atol=1.e-7)
    np.testing.assert_allclose(x['payout'][:,2],x['book'][:,2],atol=1.e-7)
    assert np.max(abs(x['goal'])-abs(target))<=1.e-9 and min((x['goal']*target).flat)>=-1.e-10
    z.capital(x,sc)
    mult=1.5 if sc=='single' else 1.
    assert (x['room'][:,4]+1.e-9>=np.maximum(x['third']/mult,x['prior'])).all()
    assert (x['decision'][:,22]+1.e-9>=np.maximum(x['third'],x['prior'])).all()
    assert np.all(x['projection'][:,3]==1.) and len(x['projection'])==982
    w=x['permission']
    kept=jm.base.cap.same(auth[:,31:38],w[:,4:11])
    kept[:,:4]=np.minimum(abs(w[:,4:8]),kept[:,:4]+auth[:,38:42])
    assert (abs(x['goal'])+1.e-9>=kept).all()
    assert np.max(abs(x['goal'])-abs(w[:,4:11]))<1.e-8
    assert (w[:,25:32]<=w[:,11:18]+1.e-10).all()
    m=x['budget'];uses=m[:,7]>1.e-10
    if k.endswith('A'):assert not uses.any()
    if uses.any():
        assert (m[uses,5]>0).all()and (m[uses,6]<=m[uses,5]+1.e-9).all()
        assert (x['release'][uses,:4].sum(1)>0).all()
        assert not uses[0]and np.max(np.diff(m[:,0])[uses[1:]])<0.
    assert np.max(np.abs(np.diff(m[:,3])))<.025/1.075+1.e-9
    for altq in [np.zeros_like(target),auth[:,31:38]*.01,auth[:,31:38],-auth[:,31:38]]:
        for j in range(len(altq)):
            assert np.array_equal(rights.priority_mask(prior[j],target[j],altq[j],auth[j,17:24],'both'),x['rights'][j,14:21].astype(bool))
    t['integrity'].append(dict(key=k,cost=c,case=sc,series=series,maxFeeError=max(abs(x['fee'].sum(1)-x['book'][:,16])),maxPnLError=max(abs(x['payout'][:,2]-x['book'][:,2])),minBacking=min(x['room'][:,4]-np.maximum(x['third']/mult,x['prior'])),leverage=mult,aboveFace=sum(x['third']>x['room'][:,4]+1.e-9),minClaim=min(x['decision'][:,22]-np.maximum(x['third'],x['prior'])),checks=4*7*len(prior),renewals=sum(uses),projection=len(x['projection'])))
def pressure_check(t,c):
    k=lead();mult,other=scales(c,k)
    for series in ('raw','risk'):
        refs0=[];mat=[]
        for sc in stages:
            tag='raw' if series=='raw'or mult==1.075 else 'risk'
            if sc=='normal':
                source=rawdir if series=='raw'else fitdir
                x=regular(c,k,source);mm=course(c,k,source)
            else:
                x=regular(c,tag,testdir,sc);mm=course(c,tag,testdir,sc)
            if series=='raw' or other==1.075:y=F.stresspath(c,'E',sc)
            elif sc=='normal':y=ref_path(c,k)
            else:y=load(testdir/f'{c}-{sc}-standard.npz')
            stamp,allrisk=downside(x,mm)
            heavy=pair.sheet(dict(x,nav=x['nav'][cut:]),1.5)['fixed']
            mat.append(heavy);refs0.append(allrisk)
            verify_path(t,c,k,sc,series,x)
            w=x['permission'];trim=w[:,25:32].sum(1)
            for v,mark in enumerate(trim):
                t['activity'].append(dict(key=k,cost=c,case=sc,series=series,day=dates[v+cut],risk=allrisk[v],severe=heavy[v],withheld=mark*S,restored=w[v,32:39].sum()*S,signal=w[v,0],active=w[v,11:18].sum()*S,approved=abs(x['goal'][v]).sum()*S))
            for kind,seq in stamp.items():
                t['stage'].append(dict(key=k,series=series,cost=c,case=sc,test=kind,hits=sum(seq>=1),peak=max(seq),day=dates[cut+int(np.argmax(seq))]))
            for phase in ('full','pre','post','late'):
                l,r=segments[phase];i=max(l-cut,0);j=r-cut
                z0=allrisk[i:j];ix=i+int(z0.argmax())
                u=metric(x,y,l,r)
                t['scenes'].append(dict(cost=c,case=sc,key=k,series=series,phase=phase,riskPeak=max(z0),day=dates[cut+ix],stage=max(stamp,key=lambda code:stamp[code][ix]),hits=sum(z0>=1.),hits15=sum(heavy[i:j]>=1.),**u))
            o=x['order'];b=x['book']
            t['fees'].append(dict(cost=c,series=series,case=sc,key=k,fill=o[:,:,1].sum()/o[:,:,0].sum(),reduce=o[:,1:,1].sum()/o[:,1:,0].sum(),fee=b[:,[14,16,17]].sum(),fund=b[:,15].sum(),transfer=b[:,16].sum(),coinDays=sum(o[:,:,1].sum(1)>1.e-10),thirdDays=sum(b[:,17]>1.e-10)))
        t['tails'].append(dict(cost=c,key=k,series=series,peak=np.max(refs0),hits=sum(np.max(refs0,0)>=1.),heavy=sum(np.max(mat,0)>=1.),peak15=np.max(mat)))
def assess(t):
    k=lead()
    def criterion(name,flag,rule):
        t['gates'].append(dict(key=k,item=name,result=rb.gate(flag),requirement=rule))
    for series in ('raw','risk'):
        for ph in ('full','late','pre','post'):
            q=pick(t['metrics'],series=series,key=k,phase=ph)
            good=all(row['relative']>=-1.e-10 and row['excessCM']>1.e-10 and row['dd']<=row['otherDD']+1.e-10 and row['sortino']>=row['otherSortino']-1.e-10 for row in q)
            criterion(series+'-'+ph,good,'相对 MS109b，两档 Calmar 提高且年化与索提诺不降、日历回撤不增')
            if series=='raw' and ph=='full':
                criterion('material',all(row['cagr']-row['otherCAGR']>=.2 for row in q)or all(row['otherDD']-row['dd']>=.05 for row in q),'原倍率对正式版双成本年化增加至少20点或回撤降低5点')
        for ph in ['full','pre','post']:
            for w in [126,252]:
                q=pick(t['windows'],key=k,series=series,phase=ph,width=w)
                criterion(series+'-'+ph+'-'+str(w),all(row['status']==rb.PASS for row in q)if len(q)==4 and min(row['count']for row in q)>=4 else None,'每档首尾达到60%，各至少4窗')
        for m in ('event','fixed'):
            q=pick(t['events'],series=series,key=k,phase='full',source=m)
            criterion(series+'-'+m,all(v['top1']<=.3 and v['top3']<=.6 for v in q)if all(v['positive']>=5 for v in q)else None,'至少五段正贡献，单一和前三上限30%与60%')
        a0=pick(t['tails'],series=series,key=k)
        criterion(series+'-tail',all(v['hits']==0 for v in a0),'1.3倍六种情景均无日级或分钟缺口')
        criterion(series+'-heavy',all(v['heavy']<=int(only(table(audit139.out,'heavy'),series='raw',cost=v['cost'],key='129E')['hits'])for v in a0),'1.5倍固定本金缺口日不多于原129E')
        criterion(series+'-lag',all(v['relative']>0 and v['excessCM']>0 for v in pick(t['scenes'],key=k,series=series,case='single',phase='full')),'同延迟下双档终值、Calmar 提高')
    criterion('matched',all(row['matched']=='1'for row in pick(both(fitdir,'fit'),key=k)),'训练波动率相对误差0.5%以内')
    for ph in ('full','pre','post','late'):
        criterion('PBO-'+ph,float(only(t['pbo'],scope='union',blocks=8,phase=ph)['pbo'])<=.20,'累计族八块不超过20%')
    qs=pick(t['dsr'],key=k,scope='union',phase='full')
    criterion('DSR',all(min(float(v['iid']),float(v['adjusted']))>=.95 for v in qs) if len(qs)==2 else None,'调整前后双档均至少95%')
    criterion('neighbors',sum(all(float(x['excessCM'])>0 for x in pick(t['neighbor'],ref='E',key=j,phase='full'))for j in neighbor())>=.7*len(neighbor()),'四项至少三项双档高于正式版 Calmar')
    for n in ('1','3'):
        q=[v for v in both(ablation,'restore')if v['ref']==parentkey(k) and v['case'].endswith(n)]
        criterion('remove-'+n,all(float(r['excessCM'])>0 and float(r['relative'])>0 for r in q) if len(q)==8 else None,'相对直接母版，按两种分段、两档排序交叉撤回，终值与 Calmar 提高')
    for b in ['E',parentkey(k)]:
        q=pick(both(rolldir,'walk'),ref=b,phase='joint')
        criterion('walk-'+b,all(float(v['excessCM'])>0 for v in q)if len(q)==4 else None,'扩展和滚动双成本 Calmar 均领先')
    for v in ['152-flat','152-lag']:
        controls0=pick(t['placebo'],key=v,ref=k,phase='full')
        criterion('time-'+v,all(float(q['excessCM'])<0 and float(q['relative'])<0 for q in controls0)if len(controls0)==2 else None,'观察压力时机是否胜过恒定折扣与延后信号，作为反证单列')
    assert not any('forward'in v['item'] or 'nominal'in v['item']for v in t['gates'])
    return rb.verdict({r['item']:r['result']for r in t['gates'] if not r['item'].startswith('time-')})

def numeric(row):
    out={}
    for k,v in row.items():
        if k in ('series','ref','key','phase','cost','source','status','best','start','end'):out[k]=v
        elif v=='':out[k]=None
        else:
            try:out[k]=float(v)
            except (TypeError,ValueError):out[k]=v
    return out
def run():
    if check(verdictdir):return
    prior=[*pathsJ[:6],blocks_ok,*pathsJ[7:10]]
    assert all(check(p)for p in prior)
    freeze(verdictdir,'153',prior,dict(count=644,history='635条历史记录加9项独立行为试验。合并主压两条收益序列后联合去重，同风险及撤回路径不作为新增候选。',selected=lead(),hurdles='独立前瞻不参与判断，等名义归因不参与判断。另报恒定与延迟折扣两项附加反证。'))
    try:
        t=defaultdict(list)
        for name in ['metrics','windows','events']:t[name]=[numeric(q)for q in table(periods,name)]
        t['neighbor']=both(neardir,'compare');t['placebo']=both(placebo,'compare')
        for c in costs:
            pressure_check(t,c)
            for s in ['raw','risk']:
                v,b,_,_=pairpaths(c,lead(),s)
                same=source(c,'129E',s)
                for ph,(l,r)in segments.items():
                    cash=(v['rows'][l:r,:3]-same['rows'][l:r,:3])*S
                    t['feedback'].append(dict(key=lead(),cost=c,series=s,phase=ph,crypto=sum(cash[:,0]),semi=sum(cash[:,1]),third=sum(cash[:,2]),net=cash.sum(),gross=v['rows'][l:r,3].mean(),parentGross=same['rows'][l:r,3].mean(),feeDays=int(sum(v['turn'][l:r]>1.e-10))))
        scores(t)
        status=assess(t)
        for name,v in t.items():
            if name not in ['metrics','windows','events']:save(verdictdir,name,v)
        end(verdictdir,'综合按冻结规则逐项验收，保留所有失败路径、账本以及对照结果。',selected=lead(),qualified=bool(status==rb.PASS),status=status,forwardGate=False,nominalGate=False,promoted=False)
    except Exception as err:failed(verdictdir,err);raise
if __name__=='__main__':run()

"""Evidence, attribution, and isolated gates. Independent forward is not a gate."""
from .z8_mti_cohort import *
out=home/'06-assessment-r1'
def omit_flags():
    return ['raw','risk']
def indexpath(c,k,series):
    if k in choices:
        return (regular(c,k),full(c,'E'),1.075,1.075) if series=='raw' else (regular(c,k,fitdir),ref_path(c,k),*scales(c,k))
    if k in CAND and series=='risk':
        p=hist.fit/f'{c}-{k}-E.npz'
        return load(p),full(c,'E'),float(only(table(hist.fit,'results-'+c),key=k,ref='E',phase='full')['scale']),1.075
    return full(c,k),full(c,'E'),1.075,1.075
def exposures(t,c,k,kind,x,y,s,s0):
    series=kind
    for ph,(l,r)in segments.items():
        parts=[('event',[(dates[i],slice(max(i,l),min(j,r)))for i,j in breaks if i<r and j>l]),('fixed',[(dates[i],slice(i,min(i+63,r)))for i in range(max(l,cut),r,63)])]
        diff=np.diff(np.log(x['nav']/y['nav']));diff[abs(diff)<1.e-12]=0.
        for name,regions in parts:
            ch={q:float(diff[j].sum())for q,j in regions}
            pos=sorted([v for v in ch.values() if v>0],reverse=True);sumlog=float(diff[l:r].sum())
            t['events'].append(dict(key=k,cost=c,series=series,phase=ph,source=name,**rb.concentration(ch),remove1=np.expm1(sumlog-sum(pos[:1])),remove3=np.expm1(sumlog-sum(pos[:3])),unassigned=sumlog-sum(ch.values())))
            if ph=='full':
                for tag,j in regions:
                    sumleg=(x['rows'][j,:3]-y['rows'][j,:3]).sum(0)*S
                    t['parts'].append(dict(key=k,cost=c,series=series,source=name,date=tag,crypto=sumleg[0],semi=sumleg[1],third=sumleg[2],log=ch[tag],relative=np.expm1(ch[tag]),removed=np.expm1(sumlog-ch[tag])))
        if ph in ('full','pre','post','late','actual'):
            for w in (126,252):
                for tail in (0,1):
                    check0=rb.windows(dates[l:r+1],x['nav'][l:r+1],y['nav'][l:r+1],w,bool(tail))
                    t['windows'].append(dict(cost=c,key=k,series=series,phase=ph,width=w,tail=tail,wins=check0['wins'],count=check0['count'],joint=sum(int(v['joint'])for v in check0['rows']),status=check0['status'],remainder=check0['remainder']))
        if k in choices:
            bb=full(c,parentkey(k));top=full(c,'124E')
            if series=='risk':
                bb=load(hist.fit/f'{c}-{parentkey(k)}-E.npz');top=load(hist.fit/f'{c}-124E-E.npz')
            # "parent" relative for paired historical paths; official risk targets can differ.
            cash=(x['rows'][l:r,:3]-bb['rows'][l:r,:3]).sum(0)*S
            flat=lambda v:np.prod(1+v['rows'][l:r,:2].sum(1))
            delta=lambda v:(x['nav'][r]/x['nav'][l])/(v['nav'][r]/v['nav'][l])-1.
            entry=x['budget'][max(0,l-cut):r-cut];cnt=len(entry)
            t['profile'].append(dict(key=k,cost=c,series=series,phase=ph,days=cnt,avg=s*entry[:,3].mean(),minBase=s*entry[:,3].min(),maxBase=s*entry[:,3].max(),lower=sum(entry[:,3]<1-1.e-9),fund=sum(entry[:,7]>1.e-10),material=sum(entry[:,7]*S>=1),totalReleased=entry[:,7].sum()*S,crypto=cash[0],semi=cash[1],third=cash[2],net=sum(cash),flat=flat(x)/flat(bb)-1,vsParent=delta(bb),vs124=delta(top),meanGross=x['rows'][l:r,3].mean(),scale=s,refScale=s0))
    for i,day in enumerate(dates):
        t['nav'].append(dict(key=k,cost=c,series=kind,day=day,i=i,nav=x['nav'][i],ref=y['nav'][i]))
    for i,v in enumerate(x['cal']):
        t['calendar'].append(dict(key=k,cost=c,series=kind,day=str(np.datetime64(dates[0])+np.timedelta64(i,'D')),i=i,nav=v))
    if k in choices:
        for yr in sorted(set(q[:4]for q in dates[1:])):
            index=np.array([d[:4]==yr for d in dates[1:]])
            t['year'].append(dict(key=k,cost=c,series=kind,year=yr,relative=np.expm1(sum(diff[index])),removed=np.expm1(sum(diff[~index]))))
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
            for phase in ('full','pre','post','late'):
                l,r=segments[phase];i=max(l-cut,0);j=r-cut
                z0=allrisk[i:j];ix=i+int(z0.argmax())
                u=metric(x,y,l,r)
                t['scenes'].append(dict(cost=c,case=sc,key=k,series=series,phase=phase,riskPeak=max(z0),day=dates[cut+ix],stage=max(stamp,key=lambda code:stamp[code][ix]),hits=sum(z0>=1.),hits15=sum(heavy[i:j]>=1.),**u))
            o=x['order'];b=x['book']
            t['fees'].append(dict(cost=c,series=series,case=sc,key=k,fill=o[:,:,1].sum()/o[:,:,0].sum(),reduce=o[:,1:,1].sum()/o[:,1:,0].sum(),fee=b[:,[14,16,17]].sum(),fund=b[:,15].sum(),transfer=b[:,16].sum(),coinDays=sum(o[:,:,1].sum(1)>1.e-10),thirdDays=sum(b[:,17]>1.e-10)))
        t['tails'].append(dict(cost=c,key=k,series=series,peak=np.max(refs0),hits=sum(np.max(refs0,0)>=1.),heavy=sum(np.max(mat,0)>=1.),peak15=np.max(mat)))
def compare_refs(t,c):
    # All controls are their original frozen economic paths.
    for k in CAND+['E','39S','JLR96']:
        for series in (['raw','risk'] if k in CAND else ['raw']):
            x,y,_,_=indexpath(c,k,series)
            t['metrics'].extend(compare_metrics(c,k,'E',x,y,series))
            exposures(t,c,k,series,x,y,1.,1.)
    for k in choices:
        for series in ['raw','risk']:
            x,y,s,ref=indexpath(c,k,series)
            t['metrics'].extend(compare_metrics(c,k,'E',x,y,series))
            exposures(t,c,k,series,x,y,s,ref)
            if k!=lead():verify_path(t,c,k,'normal',series,x)
            for ph in ('full','pre','post','late'):
                l,r=segments[ph]
                if series=='risk':
                    # Only compare the locked scale applied to each mother vs the same formal baseline.
                    parents0={key:load(hist.fit/f'{c}-{key}-E.npz') for key in CAND}
                else:parents0={key:full(c,key)for key in CAND}
                for b,v in parents0.items():
                    rel=metric(x,v,l,r)
                    t['cross'].append(dict(key=k,ref=b,cost=c,phase=ph,series=series,delta=rel['relative'],deltaCM=rel['excessCM'],volGap=vol(x,l,r)-vol(v,l,r)))
            if series=='raw':
                for b in [parentkey(k),'E']:
                    v=full(c,b)
                    t['nominal'].append(dict(key=k,cost=c,ref=b,**oldb.a.matched(x,v,0,N)))
    for k in variants_i():
        x=regular(c,k,alt);mm=course(c,k,alt)
        _,risk=downside(x,mm)
        for b,y in [('E',full(c,'E')),('129E',full(c,'129E')),('center',regular(c,lead()))]:
            t['neighbor'].append(dict(cost=c,key=k,ref=b,peakRisk=max(risk),riskHits=sum(risk>=1.),**metric(x,y,0,N)))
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
        criterion('PBO-'+ph,float(only(table(familydir,'pbo'),scope='union',blocks='8',phase=ph)['pbo'])<=.20,'累计族八块不超过20%')
    qs=pick(table(familydir,'dsr'),key=k,scope='union',phase='full')
    criterion('DSR',all(min(float(v['iid']),float(v['adjusted']))>=.95 for v in qs) if len(qs)==2 else None,'调整前后双档均至少95%')
    criterion('neighbors',all(v['excessCM']>0 for v in pick(t['neighbor'],ref='E')),'半径两档中至少70%双成本 Calmar 高于正式版')
    for n in ('1','3'):
        q=[v for v in both(alt,'restore')if v['ref']==parentkey(k) and v['case'].endswith(n)]
        criterion('remove-'+n,all(float(r['excessCM'])>0 and float(r['relative'])>0 for r in q) if len(q)==8 else None,'相对直接母版，按两种分段、两档排序交叉撤回，终值与 Calmar 提高')
    for b in ['E',parentkey(k)]:
        q=pick(both(roll,'walk'),ref=b,phase='joint')
        criterion('walk-'+b,all(float(v['excessCM'])>0 for v in q)if len(q)==4 else None,'扩展和滚动双成本 Calmar 均领先')
    assert not any('forward'in v['item'] or 'nominal'in v['item']for v in t['gates'])
    return rb.verdict({r['item']:r['result']for r in t['gates']})
def run():
    if check(out):return
    dirs=[plan,rawdir,fitdir,testdir,alt,roll,familydir]
    assert all(check(q)for q in dirs)
    freeze(out,'143-assessment',dirs,dict(lead=lead(),failure=digest(home/'06-assessment/failed_run.json'),correction='检查本金时区分旧仓占用和原来的延迟1.5倍名义。完整风险按未缩小的义务。采用原版 z8_bzw20_check_r1.capital 检查，不动模型和费用。',policy=standard,assessment='回放与申报分离。名义匹配只归因。独立前瞻不计入判定。原倍率及风险调整分别复核，其他五项只作筛选和消融。'))
    try:
        t=defaultdict(list)
        for c in costs:
            compare_refs(t,c);pressure_check(t,c)
        grade0=assess(t)
        for name,rows in t.items():save(out,name,rows)
        finish(out,selected=lead(),verdict=grade0,qualified=bool(grade0==rb.PASS),promoted=False,forwardGate=False,nominalGate=False)
    except Exception as err:failed(out,err);raise
if __name__=='__main__':run()

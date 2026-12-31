"""MS154 to MS157. Controls, validation and leg-level reconciliations."""
from .z8_mtk_proof_r1 import *
from .z8_mtk_compact import compactdir
from .z8_mtk_solo import staged,single,gkey
from .z8_mtf_audit_r1 import ret,panel,prefixcheck
from . import z8_mti_cohort as oldfamily
priorAudit=auditDir
auditDir=home/'07-audit-r1'
def candidate(c,k):
    if k==gkey:return load(file(staged,c,k,'raw'))
    if k in ('157L','157H'):return load(proofDir/f'{c}-{k}.npz')
    return series(c,k)
def scores(tab):
    base={c:[]for c in costs}
    for group in ['MS','BZW']:
        x=load(panel/f'{group}.npz')
        for c in costs:base[c].append(x[c])
    names=[*roster,*keys4,'157L','157H',gkey]
    loc={c:np.stack([ret(candidate(c,k))for k in names],1)for c in costs}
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
    for scope,x,labels,num in [('local',loc,names,len(names)),('union',{c:np.column_stack([loc[c],*base[c]])for c in costs},names+priorLabels,656)]:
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


def ledger(x,u,scale):
    # SOXX / SMH short exposure is consolidated at SOXS, never netted across instruments.
    q=x['approval'][:,14:17];g=abs(x['approval'][:,21:24]);b=x['book']
    s=scale*(S-b[:,4])*b[:,23]
    v=u['net'];sleeves=v[:,:3]+v[:,4:7];overhead=v[:,3]+v[:,7]+v[:,8]
    shared=np.divide((g*q).sum(1),g.sum(1),out=np.ones(len(g)),where=g.sum(1)>1.e-12)
    longFactor=np.column_stack([q,np.ones(len(q))])[np.arange(len(q)),u['route']]
    legs=sleeves*np.column_stack([q[:,0],q[:,0],longFactor])
    paid=np.column_stack([legs,shared*overhead])*s[:,None]
    np.testing.assert_allclose(paid.sum(1),b[:,2],atol=1.e-7,rtol=1.e-10)
    np.testing.assert_allclose(x['fee'].sum(1),b[:,16],atol=1.e-7)
    return np.column_stack([paid,-b[:,16]])
def flow(t,c,k,how):
    x=series(c,k,how)if k!=gkey else load(file(staged,c,k,how));p=staged if k==gkey else locator[k]if k in keys4 else dirs[0]
    if k=='129E':
        actual=load(hist.deep/f'{c}-129E-normal.npz')if how=='risk'else load(file(dirs[0],c,'129E','raw'))
        for n in ('nav','cal','rows','turn','goal','approval','book'):np.testing.assert_array_equal(actual[n],x[n])
        x=actual
    u=sleeve(p,c,k)
    beta=1.075 if how=='raw'else float(only(table(staged,'fit'),cost=c)['scale'])if k==gkey else scales(c,k)[0]
    paid=ledger(x,u,beta)
    for ph,(l,r)in segments.items():
        j=slice(max(l,cut)-cut,r-cut)
        net=paid[j].sum(0)
        assert abs(net.sum()-S*x['rows'][max(l,cut):r,1].sum())<1.e-5
        t['legs'].append(dict(cost=c,key=k,series=how,phase=ph,soxx=net[0],smh=net[1],direction=net[2],shared=net[3],resize=net[4],total=net.sum()))
    if how!='raw':return
    journal=table(p,c+'-'+k+'-short')
    gear=table(p,c+'-'+k+'-boost')
    orders=table(p,c+'-'+k+'-executed')
    dt=dates[cut:-1];opened=set(row['day']for row in orders if int(row['fills']))
    rawFees=np.asarray(x['book'])
    q=rawFees[:,17]>1.e-10
    core=x['order'][:,:,1].sum(1)>1.e-10
    for ph,(l,r)in segments.items():
        l=max(l,cut);start,stop=dates[l],dates[r]
        annual=(date.fromisoformat(stop)-date.fromisoformat(start)).days/365.25
        buys=[item for item in journal if start<=item['day']<stop]
        gear0=[item for item in gear if start<=item['day']<stop]
        ix=slice(l-cut,r-cut)
        change=np.asarray([d in opened for d in dates[l+1:r+1]])
        days0=sum(change|q[ix]|core[ix])
        t['activity'].append(dict(cost=c,key=k,phase=ph,ordinary=sum(w['role']=='ordinary' for w in buys),loss=sum(w['role']=='ordinary' and float(w['pnl'])<=0 for w in buys),recovery=sum(w['role']=='restore' for w in buys),cut=sum(int(w['changed'])for w in buys if w['role']=='ordinary'),resumeCut=sum(int(w['changed'])for w in buys if w['role']=='restore'),discrete=len({w['day']for w in buys if w['changed']=='1'}),gear=sum(int(w['changed']) for w in gear0),attack=sum(float(w['base'])>1. for w in gear0),pureDrift=sum((u['timing'][ix]=='drift').ravel()),explicit=sum((u['timing'][ix]=='explicit').ravel()),semiDays=sum(change),cryptoDays=sum(core[ix]),thirdDays=sum(q[ix]),union=days0,perYear=days0/annual,offclock=0))
        for g in ('SOXX','SMH'):
            z0=[it for it in buys if it['gauge']==g and int(it['changed'])]
            indices=np.unique([dt.index(it['day'])for it in z0])
            t['support'].append(dict(cost=c,key=k,phase=ph,gauge=g,count=len(z0),groups=int(len(indices)>0)+sum(np.diff(indices)>21),exited=sum(float(w['approved'])==0 for w in z0)))
def measurement(t,c,k,kind):
    x=load(file(staged,c,k,kind)) if k==gkey else series(c,k,kind)
    ref=full(c,'E') if kind=='raw' else load(staged/f'{c}-{gkey}-standard.npz') if k==gkey else benchmark(c,k)
    if k in keys4 or k in ('129E',gkey):flow(t,c,k,kind)
    t['metrics'].extend(compare_metrics(c,k,'E',x,ref,kind))
    np.testing.assert_allclose(returns(x),x['rows'][:,:3].sum(1),atol=1.e-10)
    np.testing.assert_allclose(x['cal'][days],x['nav'],rtol=1.e-10)
    for i,d in enumerate(dates):t['nav'].append(dict(cost=c,key=k,series=kind,day=d,i=i,nav=x['nav'][i],ref=ref['nav'][i]))
    for i,u in enumerate(x['cal']):t['calendar'].append(dict(cost=c,key=k,series=kind,i=i,day=str(np.datetime64(dates[0])+np.timedelta64(i,'D')),nav=u))
    if k not in [gkey,*keys4,'129E','124E','134C','144R']:return
    for b in ['E','129E','124E','134C','144R']:
        if k==b:continue
        y=ref if b=='E'else series(c,b,kind)
        t['compare'].extend(compare_metrics(c,k,b,x,y,kind))
        d=np.diff(np.log(x['nav']/y['nav']));d[abs(d)<1.e-12]=0.
        yr=np.array([v[:4]for v in dates[1:]])
        for method,parts in [('events',[(dates[l],slice(l,r))for l,r in breaks]),('fixed',[(dates[i],slice(i,min(N,i+63)))for i in range(cut,N,63)]),('year',[(tag,yr==tag)for tag in sorted(set(yr))])]:
            result={name:float(d[sl].sum())for name,sl in parts}
            pos=sorted([v for v in result.values()if v>0],reverse=True)
            t['concentration'].append(dict(cost=c,key=k,series=kind,ref=b,basis=method,**rb.concentration(result),remove1=np.expm1(sum(d)-sum(pos[:1])),remove3=np.expm1(sum(d)-sum(pos[:3])),unassigned=sum(d)-sum(result.values())))
            for tag,q in result.items():t['events'].append(dict(cost=c,key=k,series=kind,ref=b,basis=method,event=tag,log=q,relative=np.expm1(q),without=np.expm1(sum(d)-q)))
        for ph in ('full','pre','post','late'):
            l,r=segments[ph]
            cash=(x['rows'][l:r,:3]-y['rows'][l:r,:3]).sum(0)*S
            flat=lambda v:np.prod(1+v['rows'][l:r,:2].sum(1))
            t['money'].append(dict(key=k,cost=c,series=kind,phase=ph,ref=b,coin=cash[0],semi=cash[1],third=cash[2],total=sum(cash),flat=flat(x)/flat(y)-1,**oldb.a.matched(x,y,l,r)))
            if k not in [lead(),*leaders()] or b not in ('E','129E'):continue
            for w in [126,252]:
                for tail in (0,1):
                    info=rb.windows(dates[l:r+1],x['nav'][l:r+1],y['nav'][l:r+1],w,bool(tail))
                    t['windows'].append(dict(cost=c,key=k,series=kind,phase=ph,ref=b,width=w,tail=tail,wins=info['wins'],count=info['count'],joint=sum(r['joint']for r in info['rows']),remainder=info['remainder'],status=info['status']))
def integrity(t,c):
    k=lead()
    for sc in [*stages,'innerLag','innerPartial']:
        u=sleeve(locator[k],c,k) if not sc.startswith('inner') else sleeve(pressureDir,c,'157-partial'if sc=='innerPartial'else'157-delayed')
        for how in ('raw','risk'):
            x=series(c,k,how) if sc=='normal'else load(file(pressureDir,c,how,sc))
            tr=x['rights'];prev=tr[:,:7];want=tr[:,7:14];held=x['approval'][:,31:38];working=x['approval'][:,38:42]
            assert (working>=0).all()
            np.testing.assert_allclose(x['snapshots'][:,0]*x['snapshots'][:,1],held,atol=1.e-9)
            np.testing.assert_array_equal(prev[1:],want[:-1])
            z.capital(x,sc if not sc.startswith('inner')else'normal')
            for stock in [held,held*.01,held*0,-held]:
                for i in range(len(held)):
                    assert np.array_equal(rights.priority_mask(prev[i],want[i],stock[i],x['approval'][i,17:24],'both'),tr[i,14:21].astype(bool))
            paid=ledger(x,u,1.075 if how=='raw'else scales(c,k)[0])
            fees=x['book'];o=x['order']
            assert np.max(abs(x['goal'])-abs(want))<1.e-9
            t['integrity'].append(dict(cost=c,key=k,series=how,case=sc,checks=len(held)*7*4,maxError=max(abs(paid.sum(1)-fees[:,2]+fees[:,16])),minObligation=min(x['decision'][:,22]-np.maximum(x['third'],x['prior'])),fill=o[:,:,1].sum()/o[:,:,0].sum(),reduce=o[:,1:,1].sum()/o[:,1:,0].sum(),fee=fees[:,[14,16,17]].sum(),fund=fees[:,15].sum(),transfer=fees[:,16].sum(),innerDays=len(u['ret'])))
        for how in ('raw','risk'):
            q=pick(t['stress'],case=sc,cost=c,series=how,phase='full')
            assert len(q)==1
    daily=table(pressureDir,'daily-'+c)
    for how in ('raw','risk'):
        dd=pick(daily,series=how);assert len(dd)==10400
        for scope,group in [('standard',stages),('all',stages+['innerLag','innerPartial'])]:
            mat=np.array([[[float(v['peak']),float(v['fixed15'])] for v in pick(dd,case=tag)]for tag in group])
            hits=mat.max(0)
            t['stress_union'].append(dict(cost=c,key=k,series=how,scope=scope,peak=hits[:,0].max(),hits=sum(hits[:,0]>=1.),peak15=hits[:,1].max(),heavy=sum(hits[:,1]>=1.)))
def assess(t):
    k=lead()
    def test(label,value,description):t['gates'].append(dict(key=k,item=label,status=rb.gate(value),rule=description))
    for how in ('raw','risk'):
        for ph in ('full','pre','post','late'):
            v=pick(t['metrics'],key=k,series=how,phase=ph)
            test(how+'-'+ph,len(v)==2 and all(d['relative']>=-1.e-10 and d['excessCM']>1.e-10 and d['dd']<=d['otherDD']+1.e-10 and d['sortino']>=d['otherSortino']-1.e-10 for d in v),'相对正式 MS109b 双档 Calmar 提高，回撤不增，收益和索提诺不降')
            if ph=='full'and how=='raw':
                test('material',all(d['cagr']-d['otherCAGR']>=.20 for d in v)or all(d['otherDD']-d['dd']>=.05 for d in v),'年化双档提高20点或回撤降低5点')
        for ph in ('full','pre','post'):
            for width in (126,252):
                v=pick(t['windows'],key=k,series=how,phase=ph,ref='E',width=width)
                test(f'{how}-{ph}-{width}',all(d['status']==rb.PASS for d in v)if len(v)==4 and min(d['count']for d in v)>=4 else None,'每档首尾各自至少四窗，胜率均不低于60%')
        for mode in ('events','fixed'):
            v=pick(t['concentration'],key=k,series=how,ref='E',basis=mode)
            test(how+'-'+mode,all(d['top1']<=.30 and d['top3']<=.60 for d in v)if len(v)==2 and min(d['positive']for d in v)>=5 else None,'相对正式至少五个正段，最大及前三不高于30%与60%')
        test(how+'-lag',all(float(d['relative'])>0 and float(d['excessCM'])>0 for d in pick(t['stress'],series=how,phase='full',case='single')),'同延迟一期对正式版双档终值与 Calmar 提高')
        test(how+'-funds',all(d['hits']==0 for d in pick(t['stress_union'],series=how,scope='standard')),'六种场景 1.3 倍无超限')
        test(how+'-more',all(d['heavy']<=int(only(table(audit139.out,'heavy'),series='raw',cost=d['cost'],key='129E')['hits'])for d in pick(t['stress_union'],series=how,scope='standard')),'1.5倍固定本金超限日不多于原MS129E')
        test(how+'-inside',all(d['hits']==0 for d in pick(t['stress_union'],series=how,scope='all')),'含附加内层压力的资金缺口检查')
    test('match',all(v['matched']=='1'for v in pick(t['calibration'],key=k)),'训练波动差双档≤0.5%')
    for ph in ('full','pre','post','late'):
        test('PBO-'+ph,only(t['pbo'],scope='union',phase=ph,blocks=8)['pbo']<=.20,'历史累计去重八块 PBO 不超过20%')
    v=pick(t['dsr'],scope='union',phase='full',key=k)
    test('DSR',all(min(d['iid'],d['adjusted'])>=.95 for d in v)if len(v)==2 else None,'原始及调整后 DSR 至少95%')
    valid=t['validation']
    test('neighbors',all(float(d['excessCM'])>0 for d in pick(valid,test='neighbor',ref='E')),'两项邻档双成本 Calmar 高于正式版')
    for n in (1,3):
        v=[q for q in pick(valid,test='withdraw',ref='129E')if q['variant'].endswith(str(n))]
        test('withdraw-'+str(n),all(float(q['excessCM'])>0 and float(q['relative'])>0 for q in v)if len(v)==4 else None,'相对直接母版撤最佳或前三，按主压选段交叉重演并领先')
    for b in ['E','129E']:
        v=pick(valid,test='walk',ref=b)
        test('walk-'+b,all(float(q['excessCM'])>0 for q in v)if len(v)==4 else None,'扩展和滚动重演双成本 Calmar 提高')
    return rb.verdict({r['item']:r['status']for r in t['gates']})
def run():
    if check(auditDir):return
    ps=[plan,*dirs,compactdir,staged,pressureDir,proofDir]
    assert all(check(p) for p in ps)
    freeze(auditDir,'157-audit',ps+[hist.deep],dict(revision='基准配平摘要缺少分腿费用，使用逐字段一致的同版完整账本重新对账，保持原晋升条件。',failure=digest(priorAudit/'failed_run.json'),selected=lead(),posthoc=diag(gkey),family=656,attribution='以前序封存组合为对照。新增9版加2邻档及1事后单项。按主压日收益联合去重。'))
    try:
        t=defaultdict(list)
        t['stress']=both(pressureDir,'cases')
        t['validation']=both(proofDir,'validation')
        t['calibration']=[row for p in dirs+[staged] for row in table(p,'fit')]
        for c in costs:
            for k in [*roster,*keys4,gkey]:
                for typ in (['raw']if k in ['E','JLR96','39S']else ['raw','risk']):
                    measurement(t,c,k,typ)
            integrity(t,c)
        scores(t);status=assess(t)
        for name,rows in t.items():
            if name=='calibration':rows=[{f:r[f]for f in ('key','cost','scale','reference','matched','gap')}for r in rows]
            save(auditDir,name,rows)
        end(auditDir,'依据冻结判据复核。历史留后、代理及不利结果均保留，不自动晋升。',selected=lead(),qualified=bool(status==rb.PASS),verdict=status,forwardGate=False,nominalGate=False,promoted=False)
    except Exception as e:failed(auditDir,e);raise
if __name__=='__main__':run()

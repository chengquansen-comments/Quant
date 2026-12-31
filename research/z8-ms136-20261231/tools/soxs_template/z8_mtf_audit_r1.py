"""Full-sample and regime results, independent of design ranking."""
from .z8_mtf_proof import *
from .z8_mtd_family import panel
from .z8_mtf_rights import qa
from .z8_mtf_prefix import prefixcheck
audit=home/'08-audit-r1'
def select(t,**kw):return [r for r in t if all(r[n]==k for n,k in kw.items())]
def both(p,n):return [r for c in costs if (p/(n+'-'+c+'.csv')).exists() for r in table(p,n+'-'+c)]
def ret(x):return np.diff(x['nav'])/x['nav'][:-1]
def scores(tab):
    base={c:[] for c in costs}
    for group in ['MS','BZW']:
        x=load(panel/f'{group}.npz')
        for c in costs:base[c].append(x[c])
    names=list(bench)+new+list(variants())
    loc={c:np.stack([ret(data(c,k)) for k in names],axis=1) for c in costs}
    for c in costs:
        prior=base124.new+list(baseProof.variants())
        base[c].append(np.stack([ret(baseAudit.data(c,t)) for t in prior],axis=1))
        earlier=parentRun.new+list(parentProof.variants())
        base[c].append(np.stack([ret(parentRun.data(c,t))for t in earlier],axis=1))
        base[c].append(ret(load(prefixcheck/f'{c}-135P.npz'))[:,None])
        paths=[ce.c0,*([ce.c1]*4),ce.rootCE/'01b-reentry-only']
        base[c].append(np.stack([ret(load(p/f'{c}-CE0{i}-normal.npz')) for i,p in enumerate(paths)],axis=1))
    for scope,x,labels,num in [('local',loc,names,len(names)),('union',{c:np.column_stack([loc[c],*base[c]])for c in costs},names+[u+str(i)for u,n in [('oldMS',419),('oldBZ',130),('prevMS',12),('loopE',12),('postHocP',1),('CE',6)]for i in range(n)],613+len(new)+len(variants()))]:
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
    for c in costs:compare_path(data(c,'134E'),data(c,leaders()[2]))
def performance(tab,c,k):
    x=data(c,k);b=data(c,'124E')
    np.testing.assert_allclose(ret(x),x['rows'][:,:3].sum(1),atol=1.e-10)
    np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-10)
    for i,v in enumerate(x['rows']):
        tab['daily'].append(dict(key=k,cost=c,day=dates[i],end=dates[i+1],nav=x['nav'][i+1],crypto=v[0],v7=v[1],third=v[2],gross=v[3],reserve=v[7],turn=x['turn'][i]))
    for ph,(l,r)in spans.items():
        row=oldb.a.stat(x,b,l,r)
        refs={j:row['multiple']/(data(c,j)['nav'][r]/data(c,j)['nav'][l])-1. for j in bench}
        tab['metrics'].append(dict(key=k,version=fullnames()[k],cost=c,phase=ph,n=r-l,start=dates[l],end=dates[r],**row,**refs))
    if k in bench:return
    cash=(x['rows'][:,:3]-b['rows'][:,:3])*S
    for ph,(l,r)in spans.items():
        delta=cash[l:r].sum(0)
        # Accounting cash comparator with identical reserves and identical net core requests and fills.
        diff=(x['nav'][r]/x['nav'][l])/(b['nav'][r]/b['nav'][l])
        no3=lambda v:np.prod(1+v['rows'][l:r,:2].sum(1))
        u=no3(x)/no3(b)
        assert abs(np.log(diff)-np.log(u)-np.log(diff/u))<1.e-9
        tab['leg'].append(dict(key=k,cost=c,phase=ph,crypto=delta[0],v7=delta[1],third=delta[2],total=sum(delta),cashRelative=u-1,thirdInteraction=diff/u-1,
            exactReserveGap=(x['rows'][l:r,7]-b['rows'][l:r,7]).mean(),totalRelative=diff-1))
    for ref in ['124E','129E','39S','E']:
        y=data(c,ref)
        for ph in ['full','pre','post','late']:
            l,r=spans[ph]
            mat=oldb.a.matched(x,y,l,r)
            tab['static'].append(dict(key=k,cost=c,ref=ref,phase=ph,**mat))
            for w in (126,252):
                for tail in (0,1):
                    v=z.rb.windows(dates[l:r+1],x['nav'][l:r+1],y['nav'][l:r+1],w,bool(tail))
                    tab['windows'].append(dict(key=k,cost=c,ref=ref,phase=ph,length=w,tail=tail,wins=v['wins'],count=v['count'],status=v['status']))
        diff=np.diff(np.log(x['nav']/y['nav']));diff[abs(diff)<1.e-12]=0.
        yrs=np.array([d[:4]for d in dates[1:]])
        for method,parts in [('original',{dates[l]+'_'+dates[r]:slice(l,r)for l,r in a.blocks}),('fixed',{dates[l]:slice(l,min(l+63,N))for l in range(cut,N,63)}),('year',{yr:yrs==yr for yr in sorted(set(yrs))})]:
            changes={q:float(diff[ix].sum())for q,ix in parts.items()}
            for label,n in changes.items():tab['events'].append(dict(key=k,ref=ref,cost=c,method=method,group=label,relative=np.expm1(n),log=n,without=np.expm1(diff.sum()-n)))
            tab['concentration'].append(dict(key=k,cost=c,ref=ref,method=method,**z.rb.concentration(changes)))
    for ph in ['full','late','pre','post']:
        l,r=spans[ph];n=r-l
        gain=np.diff(np.log(x['nav']/b['nav']))[l:r]
        for length in (63,126):
            rng=np.random.default_rng(125000+length)
            m,t=divmod(n,length)
            base=np.r_[0.,np.cumsum(np.tile(gain,2))]
            ix=rng.integers(0,n,(2000,m));end=rng.integers(0,n,2000)
            v=np.expm1((base[ix+length]-base[ix]).sum(1)+base[end+t]-base[end])
            tab['bootstrap'].append(dict(key=k,cost=c,phase=ph,length=length,positive=float(np.mean(v>0)),low=np.quantile(v,.025),high=np.quantile(v,.975)))
def safety(tab,c):
    cases=['normal','single','half','half3','stuck','omit']
    for k in ['124E','129E','39S','E',lead()]:
        by={}
        for sc in cases:
            x=stresspath(c,k,sc)
            if k=='E' and sc=='normal':
                u=a.eng.load(z.engine9.n.W1/('normal-'+c+'.npz'))
                exact={**u,**z.engine9.splice(u,c)}
                np.testing.assert_allclose(x['nav'],exact['nav'],rtol=1.e-10)
                x=exact
            y=stresspath(c,'124E',sc)
            v=oldb.a.stat(x,y,0,N)
            book=x['book'];o=x['order']
            tab['stress'].append(dict(key=k,cost=c,case=sc,fee=book[:,[14,16,17]].sum(),fund=book[:,15].sum(),transfer=book[:,16].sum(),
                filled=o[:,:,1].sum()/max(1.e-10,o[:,:,0].sum()),reductions=o[:,1:,1].sum()/max(1.e-10,o[:,1:,0].sum()),stale=x['inv'][:,4].mean(),**v))
            for power in [1.1,1.3,1.5]:
                for tag,arr in pair.sheet(dict(x,nav=x['nav'][cut:]),power).items():
                    if tag=='upper':continue
                    by.setdefault((power,tag),[]).append(arr)
                    tab['scenario'].append(dict(cost=c,key=k,case=sc,stage=tag,power=power,hits=sum(arr>=1.),peak=max(arr),day=dates[cut+int(arr.argmax())]))
            p=mfile(c,k,sc)
            if not p.is_file():continue
            mm=load(p)
            for tag in ['equity','pending','buy_first','tie_first']:
                seq=mm['peak_'+tag];ix=seq.argmax()
                tab['minutes'].append(dict(cost=c,key=k,case=sc,stage=tag,peak=seq[ix],day=dates[cut+ix],hits=sum(seq>=1.),minutes=sum(mm['minutes']),pendingMinutes=sum(mm['pending_minutes']),riskMinutes=sum(mm['risky_minutes']),maxSubmit=max(mm['submit_error']),maxClose=max(mm['close_error'])))
                for i in np.flatnonzero(seq>=1.):
                    tab['breach'].append(dict(cost=c,key=k,case=sc,stage=tag,day=dates[cut+i],pressure=seq[i],held=mm['pending_held'][i],afterV7=mm['pending_pre'][i],afterOrders=mm['peak_pending'][i],amount=x['third'][i]))
        for (power,tag),arrs in by.items():
            p=np.max(arrs,axis=0)
            tab['peaks'].append(dict(key=k,cost=c,power=power,stage=tag,peak=max(p),hits=sum(p>=1.),day=dates[cut+p.argmax()]))
def evidence(tab,c,k,sc):
    x=stresspath(c,k,sc)
    other=stresspath(c,'129E',sc)
    trace=x['release'];signed=x['goal']
    q=x['snapshots'][:,0];value=x['snapshots'][:,1]
    actual=trace[:,:7]
    np.testing.assert_allclose(q*value,x['approval'][:,31:38],atol=1.e-9)
    expected=np.zeros_like(actual)
    for i in range(1,1300):
        target=signed[i-1];old=q[i-1];cur=q[i]
        same=np.where(old*cur>0,np.minimum(abs(old),abs(cur)),0.)
        overlap=np.maximum(0.,abs(old)*value[i-1]-np.where(old*target>0,abs(target),0.))
        expected[i]=np.minimum((abs(old)-same)*value[i-1],overlap)
        expected[i,4:]*=(old[4:]*x['proof7'][i]<0.)
    np.testing.assert_allclose(expected,actual,atol=1.e-10)
    np.testing.assert_allclose(trace[:,13:20]+np.sign(x['approval'][:,17:24])*(trace[:,20:27]-trace[:,27:34]),signed,atol=1.e-9)
    assert np.all(trace[:,9]<=trace[:,8]+1.e-9)
    assert max((trace[:,9]-trace[:,7]).cumsum())<1.e-8
    assert np.all(trace[:,11]<=.975+1.e-10)
    assert np.max(abs(signed)-abs(x['approval'][:,17:24]))<=1.e-8
    add=trace[:,24:27].sum(1);shave=trace[:,27:34].sum(1)
    assert np.all((trace[:,24:27]<1.e-10)|(x['rights'][:,18:21]>0))
    assert (trace[trace[:,8]<1.e-12,20:34]<1.e-10).all()
    if k==lead():
        for i in range(1300):
            t=trace[i]
            row=dict(key=k,cost=c,case=sc,day=dates[cut+i],phase='pre' if i<982 else 'post',confirmedCrypto=t[:4].sum(),confirmedSemi=t[4:7].sum(),newRisk=t[7],remainingAtOpen=t[8],used=t[9],oldLimit=t[10],newLimit=t[11],step=t[12],SOXS=t[24]*S,SOXL=t[25]*S,SPY=t[26]*S,approved=add[i]*S,heldBack=shave[i]*S,pressure=t[-1],nextIncrementS=(x['rows'][cut+i,1]-other['rows'][cut+i,1])*S)
            tab['daily_authority'].append(row)
            if add[i]+shave[i]>1.e-10:tab['interventions'].append(row)
    for phase,(l,r)in spans.items():
        j=slice(max(cut,l)-cut,r-cut);w=trace[j]
        idx=np.flatnonzero(add[j]>1.e-10)
        delta=(x['rows'][l:r,:3]-other['rows'][l:r,:3])*S
        tab['actions'].append(dict(key=k,cost=c,case=sc,phase=phase,receipts=sum(w[:,7]>1.e-10),coin=sum(w[:,:4].sum(1)>1.e-10),semiConfirmed=sum(w[:,4:7].sum(1)>1.e-10),repaired=len(idx),clusters=int(len(idx)>0)+sum(np.diff(idx)>21),trimmed=sum(shave[j]>1.e-10),extra=sum(add[j])*S,cut=sum(shave[j])*S,
                retCrypto=sum(delta[:,0]),retSemi=sum(delta[:,1]),retThird=sum(delta[:,2]),net=sum(delta.sum(1)),relative=(x['nav'][r]/x['nav'][l])/(other['nav'][r]/other['nav'][l])-1))
def rebalance_stats(tab,c,k):
    x=data(c,k)
    for ph,(l,r)in spans.items():
        d=(np.datetime64(dates[r])-np.datetime64(dates[l]))/np.timedelta64(1,'D')
        count=int(sum(x['turn'][l:r]>1.e-10))
        # A positive signed ledger turnover means recorded turnover, not an order count.
        tab['turn_days'].append(dict(cost=c,key=k,phase=ph,clockDays=d,nonzeroTurnover=count,annual=count*365.25/d))
    if k!=lead():return
    f=load(dd/(c+'-confirmation.npz'));crypto=((f['bought']+f['sold']).sum(1)>0)
    sem=np.array([False]*1300)
    for row in table(V,c+'-late-orders'):
        if int(row['fills']) and row['day'] in dates[cut+1:]:sem[dates.index(row['day'])-cut-1]=True
    third=x['book'][:,17]>1.e-10
    assert max(abs(f['errors']).flatten())<1.e-7
    for ph,(l,r)in spans.items():
        j=slice(max(l,cut)-cut,r-cut)
        days0=(np.datetime64(dates[r])-np.datetime64(dates[max(cut,l)]))/np.timedelta64(1,'D')
        n=int(sum((crypto|sem|third)[j]))
        tab['filled_days'].append(dict(key=k,phase=ph,cost=c,n=len(crypto[j]),crypto=sum(crypto[j]),semiInner=sum(sem[j]),thirdFees=sum(third[j]),union=n,annual=n*365.25/days0,offclock=0))

def main():
    for p in [plan,*stages,d5,dd,qa]:assert check(p)
    assert base124.check(panel) and check(prefixcheck)
    seal(audit,'135-summary-r1',[plan,*stages,d5,dd,panel,qa,prefixcheck],dict(failure=digest(home/'08-audit/failed_run.json'),revision='分组按前置决定与最终执行两路径的首次改变取并集。审计两者，不叠加利润。首组以前没有差异，区间分解合计须对上全窗。另纳入后验135P去重。',selected=lead(),checks='累计及本轮各自评分、逐仓名义与同预留现金归因、年度及63期、原14段、双成本匹配及完整执行压力与反证。'),variants())
    try:
        tab=defaultdict(list)
        for c in costs:
            for k in [*bench,*new,*variants()]:performance(tab,c,k)
            safety(tab,c)
            for k in [*bench,*new,*variants()]:rebalance_stats(tab,c,k)
            for k in [*new,*variants()]:evidence(tab,c,k,'normal')
            for sc in ('single','half','half3','stuck','omit'):evidence(tab,c,lead(),sc)
            for k in new:
                x=data(c,k);ref=read(paths[k]/'results.json')['results']['base']
                y=data(c,ref)
                if ref=='129E':y=load(file(d1,c,'129E'))
                shifts=x['room'][:,5];tr=x['rights']
                quotes=table(paths[k],f'{c}-{k}-normal-quotes')
                assert np.max(abs(x['goal'])-abs(tr[:,7:14]))<1.e-8
                assert np.all(x['room'][:,4]+1.e-8>=np.maximum(x['prior'],x['third']))
                delta=(x['rows'][:,:3]-y['rows'][:,:3]).sum(0)*S
                tab['steps'].append(dict(cost=c,key=k,base=ref,step=x['nav'][-1]/y['nav'][-1]-1,crypto=delta[0],semi=delta[1],third=delta[2],approvalChange=sum(np.any(abs(x['goal']-y['goal'])>1.e-9,1)),
                      changeBoost=sum(np.any(abs(x['approval'][:,11:13]-y['approval'][:,11:13])>1.e-9,1)),cutBoost=sum(np.any(x['approval'][:,11:13]>1.,1)),
                      owners=sum(x['ticket'][:,0]!=y['ticket'][:,0]),extra=int(sum(x['third']>.5000001)),returned=sum(shifts>1.e-10),returnAvg=shifts.mean(),events=len(quotes),classes=sum(v['legacy']!=v['used']for v in quotes),
                      changes=sum(abs(tr[:,14:21]-tr[:,21:28]).sum(1)>0)))
        for c in costs:
            for j in ['124E','129E',*new,*variants()]:
                for sc in (['normal'] if j in variants() else ['normal','half']):
                    mm=load(mfile(c,j,sc))
                    risk=np.maximum.reduce([mm['peak_'+tag]for tag in ('equity','buy_first','pending','tie_first')])
                    tab['early_risk'].append(dict(key=j,cost=c,case=sc,hits=sum(risk>=1.),peak=max(risk),day=dates[cut+int(risk.argmax())],pre=sum(risk[:982]>=1.),post=sum(risk[982:]>=1.)))
            k=lead()
            for sc in ['normal','single','half','half3','stuck','omit']:
                x=stresspath(c,k,sc)
                for j in ['124E','129E','39S','E']:
                    b=stresspath(c,j,sc)
                    for ph in ('full','pre','post'):
                        tab['stress_comparison'].append(compare(c,k,j,sc,x,b,ph))
            x=data(c,k);b=data(c,'129E')
            prefix=load(prefixcheck/f'{c}-{k}.npz')['reference']
            show=np.union1d(np.flatnonzero(prefix[:,20:34].sum(1)>1.e-10),np.flatnonzero(x['release'][:,20:34].sum(1)>1.e-10))
            log=np.diff(np.log(x['nav']/b['nav']))
            borders=[int(i)for i in show if i==show[0] or i-max(t for t in show if t<i)>21]
            if borders:assert abs(log[:cut+borders[0]].sum())<1.e-8
            for l,r in zip(borders,borders[1:]+[1300]):
                row=slice(cut+l,cut+r)
                net=(x['rows'][row,:3]-b['rows'][row,:3]).sum(0)*S
                tab['episodes'].append(dict(key=k,cost=c,start=dates[cut+l],end=dates[cut+r],days=sum((show>=l)&(show<r)),relative=np.expm1(log[row].sum()),without=np.expm1(log.sum()-log[row].sum()),crypto=net[0],v7=net[1],third=net[2],net=sum(net)))
            tt=sum(np.log1p(e['relative'])for e in tab['episodes']if e['cost']==c)
            assert abs(tt-log.sum())<1.e-9
        scores(tab);k=lead()
        for c in costs:
            for j in ['124E','129E','39S','E',k]:
                for sc in ['normal','half','half3','stuck','single','omit']:
                    x=stresspath(c,j,sc);p=pressure(x);q=mfile(c,j,sc)
                    agg=[p[n]for n in ['equity','decision','submission','fixed']]
                    m=[]
                    if q.is_file():
                        mm=load(q)
                        m=[mm['peak_'+t]for t in ['pending','equity','buy_first','tie_first']]
                    for grp,vs in [('all',agg+m),('day',agg),('minute',m)]:
                        if not vs:continue
                        risk=np.max(vs,axis=0)
                        for ph,h in [('full',slice(None)),('pre',slice(0,982)),('post',slice(982,None))]:
                            v=risk[h]
                            tab['risk_days'].append(dict(key=j,cost=c,case=sc,source=grp,phase=ph,peak=max(v),day=dates[cut+(h.start or 0)+int(v.argmax())],above95=int(sum(v>=.95)),hits=int(sum(v>=1.)),dates=' '.join(dates[cut+(h.start or 0)+t] for t in np.flatnonzero(v>=1.))))
        def test(name,passed,detail):
            tab['gates'].append(dict(key=k,item=name,verdict='不足'if passed is None else '通过'if passed else '未通过',reason=detail))
        for phase in ('full','pre','post','late','actual'):
            vv=select(tab['metrics'],key=k,phase=phase);bb=select(tab['metrics'],key='124E',phase=phase)
            test(phase,all(all(t[q]>=u[q]-1.e-10 for q in ('cagr','calmar','sortino'))and t['dd']<=u['dd']+1.e-10 for t,u in zip(vv,bb)),'年化、Calmar、索提诺、日历回撤双成本不劣')
            if phase=='full':
                test('material',all(t['cagr']-u['cagr']>=.20 for t,u in zip(vv,bb))or all(u['dd']-t['dd']>=.05 for t,u in zip(vv,bb)),'年化增加至少20点或回撤下降至少5点')
        for ph in ('full','pre','post'):
            test('PBO-'+ph,select(tab['pbo'],scope='union',phase=ph,blocks=8)[0]['pbo']<=.2,'累计八分块不高于20%')
            for w in (126,252):
                r=select(tab['windows'],key=k,ref='124E',phase=ph,length=w)
                test(str(w)+'-'+ph,all(v['wins']/v['count']>=.6 for v in r)if min(v['count']for v in r)>=4 else None,'两端非重叠胜率均至少60%')
        vv=select(tab['dsr'],key=k,scope='union',phase='full')
        test('DSR',all(v['adjusted']>=.95 for v in vv)if len(vv)==2 else None,'双成本校正均至少95%')
        for group in ['fixed','original']:
            r=select(tab['concentration'],key=k,ref='124E',method=group)
            test('events-'+group,all(t['top1']<=.3 and t['top3']<=.6 for t in r)if all(t['top1']is not None for t in r)else None,'最大与前三正贡献不高于30%及60%')
        test('neighbors',all(r['excessCM']>0 for r in tab['metrics']if r['phase']=='full'and r['key']in variants()),'恢复步幅半倍和1.5倍双成本均改善')
        for n in (1,3):
            r=[v for v in both(dd,'restore') if v['case'].endswith(str(n))]
            test('withdraw'+str(n),all(float(t['cm'])>float(t['otherCM']) and float(t['relative'])>0 for t in r)if len(r)==8 else None,'63期与原14段切回，双成本终值与Calmar仍领先')
        eq=select(both(dd,'match'),phase='full')
        for ref in ['124E','129E','39S','E']:
            r=select(eq,ref=ref)
            test('matched-'+ref,all(float(t['cm'])>float(t['otherCM'])and float(t['relative'])>0 for t in r)if len(r)==2 and all(t['matched']=='1'for t in r)else None,'匹配总名义后双成本终值及Calmar改善')
        test('lag',all(v['excessCM']>0 for v in select(tab['stress'],key=k,case='single')),'迟一期双成本Calmar改善')
        test('walk',all(float(v['excessCM'])>0 for v in select(both(dd,'walk'),ref='124E')),'扩展和滚动选模均改善')
        test('risk',not any(t['hits'] for t in select(tab['peaks'],key=k,power=1.3)),'1.3倍日级无缺口')
        test('intraday',not any(t['hits']for t in select(tab['minutes'],key=k)),'分钟、在途、买入先行情景无缺口')
        test('severe',all(select(tab['peaks'],key=k,cost=c,power=1.5,stage='fixed')[0]['hits']<=select(tab['peaks'],key='129E',cost=c,power=1.5,stage='fixed')[0]['hits'] for c in costs),'1.5倍固定本金超限日不比防守母版多')
        for ref in ['129E','39S','E']:
            test('sameCapital-'+ref,all(t[ref]>=-1.e-10 and t['calmar']>=select(tab['metrics'],key=ref,cost=t['cost'],phase='full')[0]['calmar'] for t in select(tab['metrics'],key=k,phase='full')),'同本金双档终值和Calmar不劣')
        for n in (126,252):
            for ph in ('pre','post','full'):
                l,r=spans[ph]
                for ref in ['124E','129E','39S','E']:
                    for c in costs:
                        for tail in (0,1):
                            offset=(r-l)%n if tail else 0
                            for start in range(l+offset,r-n+1,n):
                                x,y=[oldb.a.stat(data(c,t),data(c,ref),start,start+n)for t in [k,ref]]
                                tab['paired_windows'].append(dict(key=k,ref=ref,cost=c,phase=ph,n=n,tail=tail,remainder=(r-l)%n,start=dates[start],end=dates[start+n],relative=x['relative'],cm=x['excessCM'],ddDelta=x['dd']-y['dd'],better=int(x['relative']>=0 and x['dd']<y['dd'])))
        for meth in ('original','fixed'):
            r=select(tab['concentration'],key=k,ref='129E',method=meth)
            test('versusDefense-'+meth,all(v['top1']<=.3 and v['top3']<=.6 for v in r)if len(r)==2 and all(v['top1']is not None for v in r) else None,'相对防守母版最大与前三正贡献不高于30%和60%')
        test('independent',None,'冻结后真实前瞻为零')
        for n,rr in tab.items():save(audit,n,rr)
        finish(audit,selected=k,qualified=False)
    except Exception as err:failed(audit,err);raise
if __name__=='__main__':main()

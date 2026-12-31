"""Full-sample and regime results, independent of design ranking."""
from .z8_mte_proof import *
from .z8_mtd_family import panel
from .z8_mte_rights import qa
audit=home/'08-audit'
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
        paths=[ce.c0,*([ce.c1]*4),ce.rootCE/'01b-reentry-only']
        base[c].append(np.stack([ret(load(p/f'{c}-CE0{i}-normal.npz')) for i,p in enumerate(paths)],axis=1))
    for scope,x,labels,num in [('local',loc,names,len(names)),('union',{c:np.column_stack([loc[c],*base[c]])for c in costs},names+[u+str(i)for u,n in [('oldMS',419),('oldBZ',130),('prevMS',12),('CE',6)]for i in range(n)],600+len(new)+len(variants()))]:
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
    assert all(t['representative']==leaders()[2] for t in select(tab['family'],scope='local',key='129E',phase='full'))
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
    for ref in ['124E','39S','E']:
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
    for k in ['124E','39S','E',lead()]:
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
def same_inputs(tab,c,k,sc):
    x=stresspath(c,k,sc)
    gate=a.settings()['109b'];old=ce.make_permit();r=cfg(k)
    rows=[]
    for i,(t,signals) in enumerate(zip(x['approval'],x['rights'])):
        held=t[31:38];pending=np.r_[t[38:42],np.zeros(3)]
        carry=np.r_[x['decision'][i,6:10]-pending[:4],t[42:45]]
        goal=t[17:24];prev=signals[:7];want=signals[7:14];net=x['conservative'][i,4:]+goal[4:]-x['goal'][i,4:]
        args=(gate,held,pending,carry,goal,t[13],t[11:13])
        q0=old(*args,math0.book_mask(prev,want,goal),a.guard.stress,net)[0]
        q1,_,tr=policy.approve(r,old,*args,prev,want,a.guard.stress,net)
        assert np.max(abs(q1-x['goal'][i]))<1.e-7,(c,sc,i,q1,x['goal'][i])
        delta=(abs(q0)-abs(q1))*S
        if tr[8]<1.e-10 and r.queue in ('clean','both'):assert max(abs(delta))<1.e-4
        row=dict(key=k,cost=c,case=sc,day=dates[i+cut],segment='pre' if i<982 else 'post',due=tr[8],new=tr[9],line=tr[3],actual=tr[2],restricted=int(delta.sum()>1.e-4),changed=int(max(abs(delta))>1.e-4),crypto=delta[:4].sum(),semi=delta[4:].sum(),net=delta.sum())
        rows.append(row)
        if row['changed']:tab['interventions'].append(row)
    for ph in ['full','pre','post']:
        z0=[t for t in rows if ph=='full' or t['segment']==ph]
        tab['actions'].append(dict(key=k,cost=c,case=sc,phase=ph,days=len(z0),both=sum(t['due']>1.e-9 and t['new']>1.e-9 for t in z0),**{j:sum(t[j] for t in z0) for j in ['changed','restricted','crypto','semi','net']}))

def main():
    for p in [plan,*stages,d5,dd,qa]:assert check(p)
    assert base124.check(panel)
    seal(audit,'130-summary',[plan,*stages,d5,dd,panel,qa],dict(selected=lead(),checks='累计及本轮各自评分、逐仓名义与同预留现金归因、年度及63期、原14段、双成本匹配及完整执行压力与反证。'),variants())
    try:
        tab=defaultdict(list)
        for c in costs:
            for k in [*bench,*new,*variants()]:performance(tab,c,k)
            safety(tab,c)
            for sc in ('normal','half','half3','stuck'):same_inputs(tab,c,lead(),sc)
            for k in new:
                x=data(c,k);ref=read(paths[k]/'results.json')['results']['base']
                y=data(c,ref)
                if ref=='124E':y=load(file(d1,c,'124E'))
                shifts=x['room'][:,5];tr=x['rights']
                quotes=table(paths[k],f'{c}-{k}-normal-quotes')
                assert np.max(abs(x['goal'])-abs(tr[:,7:14]))<1.e-8
                assert np.all(x['room'][:,4]+1.e-8>=np.maximum(x['prior'],x['third']))
                delta=(x['rows'][:,:3]-y['rows'][:,:3]).sum(0)*S
                tab['steps'].append(dict(cost=c,key=k,base=ref,step=x['nav'][-1]/y['nav'][-1]-1,crypto=delta[0],semi=delta[1],third=delta[2],approvalChange=sum(np.any(abs(x['goal']-y['goal'])>1.e-9,1)),
                      changeBoost=sum(np.any(abs(x['approval'][:,11:13]-y['approval'][:,11:13])>1.e-9,1)),cutBoost=sum(np.any(x['approval'][:,11:13]>1.,1)),
                      owners=sum(x['ticket'][:,0]!=y['ticket'][:,0]),extra=int(sum(x['third']>.5000001)),returned=sum(shifts>1.e-10),returnAvg=shifts.mean(),events=len(quotes),classes=sum(v['legacy']!=v['used']for v in quotes),
                      changes=sum(abs(tr[:,14:21]-tr[:,21:28]).sum(1)>0)))
        scores(tab);k=lead()
        for c in costs:
            for j in ['124E','39S','E',k]:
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
        test('neighbors',all(r['excessCM']>0 for r in tab['metrics']if r['phase']=='full'and r['key']in variants()),'预留强度半倍和1.5倍双成本均改善')
        for n in (1,3):
            r=[v for v in both(dd,'restore') if v['case'].endswith(str(n))]
            test('withdraw'+str(n),all(float(t['cm'])>float(t['otherCM']) and float(t['relative'])>0 for t in r)if len(r)==8 else None,'63期与原14段切回，双成本终值与Calmar仍领先')
        eq=select(both(dd,'match'),phase='full')
        for ref in ['124E','39S','E']:
            r=select(eq,ref=ref)
            test('matched-'+ref,all(float(t['cm'])>float(t['otherCM'])and float(t['relative'])>0 for t in r)if len(r)==2 and all(t['matched']=='1'for t in r)else None,'匹配总名义后双成本终值及Calmar改善')
        test('lag',all(v['excessCM']>0 for v in select(tab['stress'],key=k,case='single')),'迟一期双成本Calmar改善')
        test('walk',all(float(v['excessCM'])>0 for v in select(both(dd,'walk'),ref='124E')),'扩展和滚动选模均改善')
        test('risk',not any(t['hits'] for t in select(tab['peaks'],key=k,power=1.3)),'1.3倍日级无缺口')
        test('intraday',not any(t['hits']for t in select(tab['minutes'],key=k)),'分钟、在途、买入先行情景无缺口')
        test('independent',None,'冻结后真实前瞻为零')
        for n,rr in tab.items():save(audit,n,rr)
        finish(audit,selected=k,qualified=False)
    except Exception as err:failed(audit,err);raise
if __name__=='__main__':main()

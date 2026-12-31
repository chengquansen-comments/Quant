"""MS119-120: compare traceable cash, returns, risk and counterevidence."""
from .z8_mtc_reverse import *
from .z8_mtb_audit import table,sub
from .z8_mtc_proof_r1 import E,panel,trace
previousAudit=Y/'05-audit'
A2=Y/'05-audit-r1'
keys=['109b','119','119c','119t','118','120','120c','120t']
def both(p,what):return [v for c in COST if (p/(what+'-'+c+'.csv')).is_file() for v in table(p,what+'-'+c)]
def allget(c,k):
    if k in branches:return view(c,k)
    return older.data(c,k)
def combine_family(emit):
    trials0=[*prev.ablate,*x90.versions,*origin.newkeys,*checks.variants(),*pa.newkeys,*ap.variants(),*oldb.newkeys,*bproof.variants(),*branches]
    m.d.locally(prev.score_family,get=allget,ablate=trials0)(emit,keys)
    for ph in ('full','pre','post'):
        l,r=spans[ph]
        for scope,ks in [('pair',['109b','119','118','120']),('batch',keys)]:
            unique=[];seen=set()
            for k in ks:
                token=b''.join(np.rint(z.ret(view(c,k))[l:r]*1.e10).astype(np.int64).tobytes()for c in COST)
                if token not in seen:unique.append(k);seen.add(token)
            x={c:np.stack([z.ret(view(c,k))[l:r]for k in unique],1)for c in COST}
            for n in (6,8):
                info=rb.audit.pbo(x,n,unique)
                emit('pbo',scope=scope,phase=ph,blocks=n,total=len(ks),unique=len(unique),pbo=info['pbo'],ties=sum(t['rank_fraction']==.5 for t in info['splits']))
def comparisons(c,k,b,emit):
    x= view(c,k);y=view(c,b)
    diff=np.diff(np.log(x['nav']/y['nav']))
    yrs=np.array([d[:4]for d in dates[1:]])
    for group,chunks in [('block',{dates[l]+'_'+dates[r]:slice(l,r) for l,r in blocks}),('year',{t:yrs==t for t in np.unique(yrs)}),
        ('merged',{dates[l]+'_'+dates[r]:slice(l,r)for l,r in [*[(l,r)for l,r in blocks if l!=888 and r!=888],(767,1009)]})]:
        vals={a0:float(diff[sl].sum())for a0,sl in chunks.items()}
        assert abs(sum(vals.values())-diff.sum())<1.e-9
        for n,pnl in vals.items():
            emit('events',key=k,ref=b,cost=c,group=group,name=n,delta=pnl,relative=np.expm1(pnl),without=np.expm1(diff.sum()-pnl))
        emit('concentration',cost=c,key=k,ref=b,group=group,**rb.concentration(vals))
    for ph in ['full','pre','post','original']:
        l,r=spans[ph]
        for n in (126,252):
            for end in (0,1):
                u=rb.windows(dates[l:r+1],x['nav'][l:r+1],y['nav'][l:r+1],n,bool(end))
                emit('windows',key=k,ref=b,cost=c,phase=ph,window=n,tail=end,wins=u['wins'],count=u['count'],status=u['status'])
        rng=np.random.default_rng(119120)
        n=r-l;m0,rem=divmod(n,126);part=diff[l:r]
        partial=np.r_[0.,np.cumsum(np.tile(part,2))]
        ix=rng.integers(0,n,size=(2000,m0));last=rng.integers(0,n,2000)
        draw=np.expm1((partial[ix+126]-partial[ix]).sum(1)+partial[last+rem]-partial[last])
        emit('bootstrap',key=k,ref=b,cost=c,phase=ph,positive=float(np.mean(draw>0)),low=np.quantile(draw,.025),high=np.quantile(draw,.975))
        ratio=x['rows'][l:r,3].mean()/y['rows'][l:r,3].mean()
        comp=(y['rows'][l:r,:3]*ratio).sum(1)
        curve=np.r_[1.,np.cumprod(1.+comp)]
        index=rb.engine.nav_stats(curve,dates[l:r+1])
        v=a.stat(x,y,l,r)
        emit('static',key=k,ref=b,cost=c,phase=ph,ratio=ratio,relative=x['nav'][r]/x['nav'][l]/curve[-1]-1,
           cm=v['calmar'],otherCM=index['calmar'],cagr=v['cagr'],otherCAGR=curve[-1]**(365.25/(days[r]-days[l]))-1)
def attribution(c,k,b,emit):
    chain=[b,k+'c',k+'t',k]
    x0=view(c,b);x3=view(c,k)
    for ph,(l,r)in spans.items():
        change=0.
        for i,j0 in zip(chain,chain[1:]):
            oldx=view(c,i);v=view(c,j0)
            delta=v['rows'][l:r]-oldx['rows'][l:r]
            m0=delta[:,:3].sum(0)*S
            gross=lambda u:u['nav'][r]/u['nav'][l]
            inc=np.log(gross(v)/gross(oldx));change+=inc
            emit('decompose',pair=k,cost=c,phase=ph,before=i,after=j0,crypto=m0[0],semi=m0[1],third=m0[2],net=m0.sum(),
                log=inc,relative=np.expm1(inc),ann=gross(v)**(365.25/(days[r]-days[l]))-gross(oldx)**(365.25/(days[r]-days[l])),
                coreDelta=delta[:,4:6].sum(1).mean(),reserveDelta=delta[:,7].mean())
        w=x0['rows'][l:r]
        cash=(x3['rows'][l:r,:3]-w[:,:3]).sum(0)*S
        assert abs(change-np.log(gross(x3)/gross(x0)))<1.e-9
        emit('difference',pair=k,ref=b,cost=c,phase=ph,crypto=cash[0],semi=cash[1],third=cash[2],net=sum(cash),
          recovered=(cash[0]+cash[1])/(-cash[2])if abs(cash[2])>.01 else '',relative=np.expm1(change),
          flatCounter=gross(x0)/np.prod(1+w[:,:2].sum(1))-1,dividend=gross(x0)/gross(x3)-1)
    obj=panel(c,b,'normal');labels=obj['assets'].astype(str)
    groups=np.where((obj['prior']>1.e-10)&(labels!=np.roll(labels,1)),'MIX',labels)
    for sym in np.unique(groups):
        mask=groups==sym
        cash=x0['rows'][CUT:,2][mask]*S
        emit('month',key=b,cost=c,winner=str(sym),n=int(sum(mask)),active=int(sum(abs(cash)>1.e-7)),cash=cash.sum())
    for ph in ('original','dual','post'):
        l,r=spans[ph]
        for key in chain:
            xx=panel(c,key,'normal');q=slice(l-CUT,r-CUT)
            book=xx['book'][q];o=xx['order'][q]
            f=lambda x:x[...,1].sum()/max(x[...,0].sum(),1.e-10)
            t=xx['approval'][q,11:13]
            emit('execution_cost',key=key,cost=c,phase=ph,orders=o[:,:,8].sum(),fills=f(o),buy=f(o[:,0]),sell=f(o[:,1:]),idle=book[:,9].mean()/S,
              v7fee=sum(book[:,16]),cryptoFee=sum(book[:,14]),thirdfee=sum(book[:,17]),funding=sum(book[:,15]),
              thirdTurn=sum(book[:,13]),coreTurn=sum(book[:,11])+sum(book[:,12]),enhanced=sum((t>1+1.e-10).any(1)),boostC=t[:,0].mean(),boostV=t[:,1].mean())
def hazards(c,k,b,emit):
    XX={k:{},b:{}}
    for s in scenes:
        y=panel(c,b,s);x=panel(c,k,s)
        for i,w in [(k,x),(b,y)]:
            v=a.stressrow(w,y,s)
            emit('execution',key=i,cost=c,case=s,ref=b,**v)
            if s=='native':continue
            for power in [1.1,1.3,1.5]:
                oldx=sheet(y,power)
                for field,pres in sheet(w,power).items():
                    if field=='upper':continue
                    before=oldx[field]
                    emit('stress',key=i,cost=c,case=s,power=power,stage=field,hits=sum(pres>=1.),added=sum((pres>=1.)&(before<1.)),avoided=sum((pres<1.)&(before>=1.)),peak=max(pres))
                    XX[i].setdefault((power,field),[]).append(pres)
            if s in ['normal','half','stuck']:
                mm=eng.load(trace(i,c,s))
                for mark in ['equity','pending','buy_first','tie_first']:
                    v0=mm['peak_'+mark];ix=int(v0.argmax())
                    emit('minute',key=i,cost=c,case=s,stage=mark,peak=max(v0),day=dates[CUT+ix],hits=sum(v0>=1.),minutes=sum(mm['minutes']),
                      pendingMinutes=sum(mm['pending_minutes']),riskMinutes=sum(mm['risky_minutes']),maxSubmit=max(mm['submit_error']),maxClose=max(mm['close_error']))
    for i,group in XX.items():
        for (power,field),xx in group.items():
            peak=np.max(xx,0);emit('union',key=i,cost=c,power=power,stage=field,hits=sum(peak>=1.),peak=max(peak),day=dates[CUT+int(peak.argmax())])
def audit():
    for folder in [PLAN,P,E,U,Q]:valid(folder)
    seal(A2,'MS119-120-audit',[PLAN,P,E,U,Q,older.A2],dict(failure=digest(previousAudit/'failed_run.json'),correction='输出表形参重名，仅更正输出函数，旧回放和已冻结评分不动。',versions=names,method='收盘Calmar、日历回撤、两档Sortino和各仓归因。三仓到同预留现金、解除预留保留原增强日、完全双核逐层差异。三仓优点按母版月选期间归类，交接另计。再查去布油、成交不足与原生窗口。历史同窗联合去重，按原标准和历史路径诊断。分别对比，并在各对内复核。'),names)
    out={}
    def emit(dataset,**x):out.setdefault(dataset,[]).append(x)
    for c in COST:
        for k in keys:
            x=view(c,k);b=basekey(k);orig=view(c,b)
            np.testing.assert_allclose(x['nav'],x['cal'][days],rtol=1.e-10)
            np.testing.assert_allclose(x['nav'][1:]/x['nav'][:-1]-1,x['rows'][:,:3].sum(1),atol=1.e-10)
            if k in branches:
                same_reserve=branches[k][1]=='cash'
                np.testing.assert_allclose(x['rows'][:,7],orig['rows'][:,7]if same_reserve else 0.,atol=1.e-10)
                assert np.max(abs(x['rows'][:,[2,6]]))<1.e-10
                # The omitted sleeve's resize fees belong to the core V7 ledger.
                check=panel(c,k,'normal')['book']
                np.testing.assert_allclose(check[:,3]+check[:,16],0.,atol=1.e-7)
                np.testing.assert_allclose(check[:,[5,13,17]],0.,atol=1.e-9)
            for i,v in enumerate(x['rows']):
                emit('daily',key=k,cost=c,day=dates[i],end=dates[i+1],nav=x['nav'][i+1],crypto=v[0],v7=v[1],third=v[2],gross=v[3],c=v[4],s=v[5],t=v[6],reserve=v[7],turn=x['turn'][i])
            for phase,(l,r) in spans.items():
                row=a.stat(x,orig,l,r)
                d=x['cal'][days[l]:days[r]+1];dd=1-d/np.maximum.accumulate(d)
                emit('metrics',key=k,version=names[k],ref=b,cost=c,phase=phase,start=dates[l],end=dates[r],n=r-l,**row,
                    d15=int(sum(dd>=.15)),withdrawal=abs(x['rows'][l:r,2]).sum(),equityGain=sum(x['rows'][l:r,:3].sum(1))*S)
        for k,b in pairs.items():
            comparisons(c,k,b,emit);comparisons(c,b,k,emit)
            hazards(c,k,b,emit);attribution(c,k,b,emit)
        comparisons(c,'120','119',emit)
        print(c,'pair audit',flush=True)
    combine_family(emit)
    def take(t,**criteria):return sub(out[t],**criteria)
    for k,b in pairs.items():
        def gate(code,ok):emit('checks',key=k,ref=b,item=code,verdict='证据不足'if ok is None else '通过'if ok else '未通过')
        for ph in ('full','pre','post'):
            gate('four-'+ph,all(all(float(row[v])>=float(old[v])-1.e-10 for v in ('cagr','calmar','sortino'))and row['dd']<=old['dd']+1.e-10 for row,old in zip(take('metrics',key=k,phase=ph),take('metrics',key=b,phase=ph))))
            gate('PBO-'+ph,take('pbo',scope='all',blocks=8,phase=ph)[0]['pbo']<=.2)
            for length in [126,252]:
                vv=take('windows',key=k,ref=b,phase=ph,window=length)
                gate(str(length)+'-'+ph,all(r['wins']>=.6*r['count']for r in vv) if min(r['count']for r in vv)>=4 else None)
        dsr=take('dsr',scope='all',key=k,phase='full')
        gate('DSR',all(v['adjusted']>=.95 for v in dsr)if len(dsr)==2 else None)
        conc=take('concentration',key=k,ref=b,group='block')
        gate('events',all(v['top1']<=.3 and v['top3']<=.6 for v in conc)if all(v['top1']is not None for v in conc)else None)
        for n in [1,3]:
            vv=[v for v in both(U,'restore')if v['key']==k and v['case']in ('main'+str(n),'stress'+str(n))]
            gate('restore'+str(n),all(float(v['relative'])>0 and float(v['cm'])>float(v['otherCM'])for v in vv)if len(vv)==4 else None)
        gate('delay',all(v['delta']>0 for v in take('execution',key=k,case='single')))
        gate('pressure',all(v['hits']==0 for v in take('union',key=k,power=1.3)))
        gate('minute',all(v['hits']==0 for v in take('minute',key=k)))
        mv=sub(both(U,'match'),key=k,phase='full')
        gate('matched',all(float(r['cm'])>float(r['otherCM'])for r in mv) if len(mv)==2 and all(r['matched']=='1'for r in mv)else None)
        w=sub(both(U,'walk'),key=k,selected='combined')
        gate('walk',all(float(r['excessCM'])>1.e-10 for r in w)if len(w)==4 else None)
        gate('neighbors',None);gate('forward',None)
    for f,rows in out.items():tab(A2/f'{f}.csv',rows)
    done(A2,keep_original=True)
if __name__=='__main__':
    try:audit()
    except Exception as exc:fail(A2,exc);raise

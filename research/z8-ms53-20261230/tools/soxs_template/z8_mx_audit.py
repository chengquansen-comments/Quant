"""Validation of complete compound indices, same expenditure, duration and risk."""
from .z8_mx_origin import *
from . import z8_mx_stress as pressure
import io
from math import factorial
Q=HOME/'07-review'
allids=ids|more
def data(c,k):
    if k in spec:return joint(c,k)
    return load(L/f'{c}-{k}.npz')
def tab(path,rows):
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    val=buf.getvalue().encode('utf-8-sig')
    if path.exists():assert path.read_bytes()==val
    else:atomic_write(path,val)
def dd(x):
    u=1-x/np.maximum.accumulate(x);ix=np.flatnonzero(u<1.e-12)
    e=np.maximum.reduceat(u,ix)
    low=int(u.argmax());top=int(np.argmax(x[:low+1]))
    return dict(n10=int(sum(e>=.1)),n15=int(sum(e>=.15)),n20=int(sum(e>=.2)),d20=int(sum(u>=.2)),
       longest=int(max(np.diff(np.r_[ix,len(x)]))-1),peak=top,trough=low,recover=next((int(i)for i in ix if i>low),-1))
def stat(x,y,l,h):
    base=metric(x,l,h)
    r=ret(x)[l:h];b=ret(y)[l:h];m0=x['rows'][l:h]
    n=h-l;yrs=(days[h]-days[l])/365.25
    d=dd(x['cal'][days[l]:days[h]+1])
    for k in ('peak','trough','recover'):
        d[k]=str(np.datetime64(dates[l])+np.timedelta64(d[k],'D'))if d[k]>=0 else ''
    base.update(d)
    return dict(**base,relative=base['multiple']/(y['nav'][h]/y['nav'][l])-1,excessCM=base['calmar']-metric(y,l,h)['calmar'],
      sharpe=r.mean()/r.std(ddof=1)*math.sqrt(252),sortino=r.mean()/np.sqrt(np.mean(np.minimum(0,r)**2))*math.sqrt(252),
      tailLoss=-np.sort(r)[:int(np.ceil(n*.05))].mean(),worst=min(r),upcapture=r[b>0].sum()/b[b>0].sum(),
      turn=x['turn'][l:h].sum()/yrs,crypto=m0[:,4].mean(),semi=m0[:,5].mean(),third=m0[:,6].mean(),reserve=m0[:,7].mean(),
      cashC=m0[:,0].sum()*S,cashV=m0[:,1].sum()*S,cashT=m0[:,2].sum()*S,
      vsCash=base['multiple']/np.prod(1+m0[:,:2].sum(1))-1)
def matched(x,y,l,h):
    """Apply each sleeve's mean exposure ratio to its own realized net contribution; no fictional fills."""
    a=x['rows'][l:h];b=y['rows'][l:h]
    f=a[:,4:7].mean(0)/b[:,4:7].mean(0)
    comp=b[:,:3]@f
    index=np.r_[1.,np.cumprod(1.+comp)]
    assert min(index)>0
    np.testing.assert_allclose((b[:,4:7]*f).mean(0),a[:,4:7].mean(0),atol=1.e-10)
    g=metric(x,l,h);ref=rb.engine.nav_stats(index,dates[l:h+1])
    return dict(cRatio=f[0],sRatio=f[1],tRatio=f[2],cm=g['calmar'],refcm=ref['calmar'],relative=g['multiple']/index[-1]-1,
                delta=g['calmar']-ref['calmar'])
def history(emit):
    family=list(spec)
    for name,archive,ix in [('local',None,0),('broad',j.A/'combined.npz',0),('old',j.A/'old.npz',CUT)]:
        mat={c:np.column_stack([ret(joint(c,k))[ix:]for k in family])for c in COST}
        tags=family.copy()
        if archive:
            z=load(archive)
            if not ix:
                for c in COST:np.testing.assert_allclose(z[c][:,list(z['keys']).index('R')],ret(joint(c,'R')),atol=1.e-10)
            for c in COST:mat[c]=np.c_[mat[c],z[c]]
            tags+=z['keys'].tolist()
        if ix:
            for folder in [SV/'combo',rt.out]:
                for path in sorted(folder.glob('main-*.npz')):
                    key=path.stem[5:];tags.append(key)
                    for c in COST:mat[c]=np.c_[mat[c],ret(load(folder/f'{c}-{key}.npz'))]
        used={}
        for i in range(len(tags)):
            h=hashlib.sha256(b''.join(np.rint(mat[c][:,i]*1e10).astype(np.int64).tobytes()for c in COST)).digest()
            used.setdefault(h,i)
        for unique,ls in [(0,list(range(len(tags)))),(1,list(used.values()))]:
            y={c:mat[c][:,ls]for c in COST}
            for count in (6,8):
                test=rb.audit.pbo(y,count,[tags[t]for t in ls])
                emit('pbo',scope=name,returns=N-ix,unique=unique,n=len(ls),blocks=count,pbo=test['pbo'],
                     ties=sum(a['rank_fraction']==.5 for a in test['splits']))
            if unique:
                for k in mains+['05','11','12']:
                    if tags.index(k)in ls:
                        for c in COST:emit('dsr',scope=name,cost=c,key=k,n=len(ls),**rb.dsr(y[c],ls.index(tags.index(k)),len(tags)))
        for i,t in enumerate(tags):emit('family',scope=name,source=i,key=t,distinct=int(i in used.values()))
def stressrow(z,ref,s):
    size=len(z['nav'])-1
    assert size==(94 if s=='native'else 1300)
    ds=dates[-size-1:]
    a,b=[rb.engine.nav_stats(t['nav'],ds)for t in (z,ref)]
    def risk0(x):
        v=x['cal']
        return max(1-v/np.maximum.accumulate(v))
    extreme=stresspeak=over=bound=fill=fees=funding=stale=credit=''
    if s!='native':
        actual,overlap=pressure28(z,1.3,.45,.15)
        extreme=int(sum(actual>=1));stresspeak=float(max(actual));over=int(sum(overlap>=1));bound=float(max(overlap))
        orders=z['order'];book0=z['book']
        fill=orders[:,:,1].sum()/max(orders[:,:,0].sum(),1.e-10)
        fees=book0[:,[14,16,17]].sum();funding=book0[:,15].sum();credit=book0[:,16].sum()
        stale=z['inv'][:,4].mean()
    return dict(n=size,first=ds[0],last=ds[-1],relative=z['nav'][-1]/ref['nav'][-1]-1,
         total=z['nav'][-1]/z['nav'][0]-1,cm=a['calmar'],refcm=b['calmar'],delta=a['calmar']-b['calmar'],
         dd=risk0(z),refdd=risk0(ref),days20=dd(z['cal'])['d20'],hits=extreme,peak=stresspeak,overlaps=over,bound=bound,
         fill=fill,fees=fees,finance=funding,transfer=credit,stale=stale)
def analyze():
    for f in [P,pressure.Z,Y,L]:checkcodes(f)
    seal(Q,'audit',dict(plan='原参选组不变。对照两套基准，三仓各自同均名义并列组合实际缩放；三因素所有排列做Shapley加总核对。已见历史和无效结果均保留。',additional=more),[U,P,pressure.Z,Y,L,j.A,rt.out,SV/'combo'])
    results={}
    def emit(name,**v):results.setdefault(name,[]).append(v)
    stats={};calcs={};cuts={};ranks={}
    years={}
    for year in range(2021,2027):
        idx=[i for i,d in enumerate(dates[1:])if d[:4]==str(year)]
        years[str(year)]=idx[0],idx[-1]+1
    for c in COST:
        for k in allids:
            x=data(c,k)
            for b in ('R','B'):
                y=joint(c,b)
                for ph,(l,h) in (spans|years).items():
                    g=stat(x,y,l,h)
                    emit('metrics',cost=c,key=k,version=allids[k],ref=b,phase=ph,start=dates[l],end=dates[h],n=h-l,**g)
                    stats[c,k,ph]=g
                    if ph in spans:emit('equal',cost=c,key=k,ref=b,phase=ph,**matched(x,y,l,h))
                if k not in spec or k==b:continue
                incr=np.diff(np.log(x['nav']/y['nav']))
                events={dates[l]:sum(incr[l:h])for l,h in blocks}
                np.testing.assert_allclose(sum(events.values()),np.log(x['nav'][-1]/y['nav'][-1]),atol=1.e-10)
                conc=rb.concentration(events)
                cuts[c,k,b]=conc
                emit('concentration',cost=c,key=k,ref=b,**conc)
                for ix,(l,h)in enumerate(blocks):
                    gain=sum(incr[l:h])
                    emit('episodes',cost=c,key=k,ref=b,block=ix,start=dates[l],end=dates[h],logGain=gain,arithWithout=np.expm1(sum(incr)-gain))
                for ph in ['full','pre','post']:
                    l,h=spans[ph]
                    for width in [126,252]:
                        for tail in (False,True):
                            w=rb.windows(dates[l:h+1],x['nav'][l:h+1],y['nav'][l:h+1],width,tail)
                            for line in w.pop('rows'):emit('periods',cost=c,key=k,ref=b,phase=ph,width=width,tail=tail,**line)
                            emit('windows',cost=c,key=k,ref=b,phase=ph,width=width,tail=tail,**w)
                            calcs[c,k,b,ph,width,tail]=w['status']
        # Additive log-wealth decomposition averages the marginal gain over all six orders.
        order={0:'R',1:'01',2:'02',4:'03',3:'04',5:'05',6:'06',7:'07'}
        for ph in spans:
            v={i:math.log(stats[c,k,ph]['multiple'])for i,k in order.items()}
            shap={}
            for bit,n in [(1,'crypto'),(2,'semi'),(4,'third')]:
                shap[n]=sum((v[i|bit]-v[i])*factorial(i.bit_count())*factorial(2-i.bit_count())/6 for i in order if not i&bit)
            diff=v[7]-v[0]
            np.testing.assert_allclose(sum(shap.values()),diff,atol=1.e-12)
            emit('shapley',cost=c,phase=ph,**shap,total=diff,interaction=diff-sum(v[i]-v[0]for i in (1,2,4)))
        for k in mains+['01','05','11','12','R','B']:
            x=joint(c,k)
            late=load(latefile(c,k))
            for i in range(N):
                r=x['rows'][i]
                emit('daily',key=k,cost=c,day=dates[i],end=dates[i+1],net=sum(r[:3]),index=x['nav'][i+1],
                    crypto=r[0],v7=r[1],third=r[2],gross=r[3],reserve=r[7],turn=x['turn'][i],source='proxy'if i<CUT else 'frozen-engine')
            for s in (['normal',*cases]if k in [*pressure.targets,'R','B']else ['normal']):
                z=late if s=='normal'else anchored(c,k,s)if k in anchor else load(pressure.Z/f'{s}-{c}-{k}.npz')
                for b in ('R','B'):emit('execution',cost=c,key=k,ref=b,scenario=s,**stressrow(z,anchored(c,b,s),s))
        payload=read_json(Y/f'{c}.json')
        for row in payload['matches']:emit('matched',**row)
        for row in payload['withdraw']:emit('withdraw',**row)
        for method in ['expand','rolling']:
            x=load(Y/f'{method}-{c}.npz')
            for b in ['R','B']:
                emit('walk',cost=c,ref=b,method=method,first=dates[504],until=dates[-1],**stat(x,joint(c,b),504,N))
    for ph in spans:
        for k in allids:
            score=min(stats[c,k,ph]['calmar']for c in COST)
            ranks[k,ph]=score
            emit('ranks',phase=ph,key=k,version=allids[k],eligible=int(k in contest),minimum=score)
    assert max(contest,key=lambda k:ranks[k,'full'])=='10'
    history(emit)
    def has(k,b,n):return [q for q in results[n] if q['key']==k and q['ref']==b]
    for k in mains:
        for b in ['R','B']:
            mm=has(k,b,'matched');ww=has(k,b,'withdraw')
            both=lambda q:all(stats[c,q,'full']['calmar']>stats[c,b,'full']['calmar'] for c in COST)
            alt=near if k=='07'else ['26','27','29','30']
            fraction=np.mean([both(q)for q in alt])
            emit('gates',key=k,ref=b,full=both(k),both_phases=all(stats[c,k,ph]['calmar']>stats[c,b,ph]['calmar'] for c in COST for ph in ['pre','post']),
                 match=all(t['error']<=.001 and t['relative']>0 and t['cm']>t['refcm']for t in mm),
                 delay=all(t['relative']>0 and t['delta']>0 for t in has(k,b,'execution')if t['scenario']=='single'),
                 hit126=all(calcs[c,k,b,'full',126,e]==rb.PASS for c in COST for e in [True,False]),
                 hit252=all(calcs[c,k,b,'full',252,e]==rb.PASS for c in COST for e in [True,False]),
                 omit=all(t['relative']>0 and t['calmar']>t['refcm']for t in ww if t['n']==1),
                 omit3=all(t['relative']>0 and t['calmar']>t['refcm']for t in ww if t['n']==3),
                 event=all(cuts[c,k,b]['positive']>=5 and cuts[c,k,b]['top1']<=.30 and cuts[c,k,b]['top3']<=.60 for c in COST),
                 neighbor=fraction,passNeighbor=fraction>=.70,dsr=all(t['adjusted']>=.95 for t in results['dsr'] if t['key']==k),
                 pbo=all(t['pbo']<=.20 for t in results['pbo']if t['blocks']==8),walk=all(t['excessCM']>0 for t in results['walk'] if t['ref']==b),forward=0,qualified=False)
    for n,rows in results.items():tab(Q/(n+'.csv'),rows)
    sealend(Q,paths=len(allids),main='07',winner='10',notes='不计等价实现，不作晋升。')
if __name__=='__main__':
    try:analyze()
    except Exception as e:fail(Q,e);raise

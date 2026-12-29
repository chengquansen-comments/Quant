"""Joint post-HYPE diagnostics. No optimization or promotion."""
from .z8_mh_checks_r2 import *
import hashlib
T=H/'08-audit-r1'
def selection():
    sel=read_json(K/'selected.json')
    return [sel[p]['observed'] for p in parents]
def exposure_groups(emit,x,y,c,k):
    for ph in ['pre','full','post']:
        l,h=spans[ph]
        for width in [126,252]:
            for reverse in [False,True]:
                w=rb.windows(dates[l:h+1],x['nav'][l:h+1],y['nav'][l:h+1],width,reverse)
                emit('windows',cost=c,key=k,phase=ph,width=width,tail=int(reverse),wins=w['wins'],n=w['count'],status=w['status'])
                for q in w['rows']:emit('periods',cost=c,key=k,phase=ph,width=width,tail=int(reverse),**q)
def roll_check(emit,sel):
    group=list(allkeys)
    combined=eng.load(j.A/'combined.npz')
    family=list(z.spec)
    primary=[*group,*family]
    mat={c:np.column_stack([ret(hist(c,k)if k in group else z.joint(c,k))for k in primary])for c in COST}
    for run,names0,base0 in [('current',primary,mat),('prior',primary+list(combined['keys']),{c:np.c_[mat[c],combined[c]]for c in COST})]:
        for ph,l in [('full',0),('post',LAUNCH)]:
            matrix={c:base0[c][l:]for c in COST};unique={}
            for i in range(len(names0)):
                h=hashlib.sha256(b''.join(np.rint(matrix[c][:,i]*1.e10).astype(np.int64).tobytes()for c in COST)).hexdigest()
                unique.setdefault(h,i)
                emit('tests',scope=run,phase=ph,i=i,key=names0[i],retain=int(unique[h]==i))
            for filtered,ix in [(0,range(len(names0))),(1,list(unique.values()))]:
                v={c:matrix[c][:,ix]for c in COST};keys=[names0[i] for i in ix]
                for n in [6,8]:
                    q=rb.audit.pbo(v,n,keys)
                    emit('pbo',scope=run,phase=ph,dedup=filtered,trials=len(ix),blocks=n,pbo=q['pbo'],ties=sum(r['rank_fraction']==.5 for r in q['splits']))
                    for row in q['splits']:emit('folds',scope=run,phase=ph,dedup=filtered,blocks=n,**row)
                if not filtered:
                    for c in COST:
                        for k in sel:
                            d=rb.dsr(v[c],keys.index(k),len(keys))
                            emit('dsr',scope=run,phase=ph,cost=c,key=k,**d)
def analyze():
    check(K)
    sel=selection()
    lock(T,'audit',dict(repair=digest(H/'04-audit/failed_run.json'),selected=sel,research=protocol,decision='新窗口全体保留，列入篮后及全期兼顾结果；PBO含邻域、无效和既往已知同窗，DSR不作增量证明。缺独立前瞻。'),[I,P,B,V,J,K,a.Q,j.A],allnames)
    tables={}
    def emit(table,**row):tables.setdefault(table,[]).append(row)
    sections=spans|dict(native=(N-94,N))
    for year in range(2021,2027):
        ix=[i for i,t in enumerate(dates[1:])if t[:4]==str(year)]
        sections[str(year)]=(ix[0],ix[-1]+1)
    for k in [*controls,*allkeys]:
        b=k[:2] if k in allkeys else 'R'
        for c in COST:
            x,y=hist(c,k),hist(c,b)
            assert x['nav'].shape==(N+1,) and np.isfinite(x['cal']).all() and min(x['cal'])>0
            np.testing.assert_allclose(x['cal'][days],x['nav'],rtol=1.e-10)
            np.testing.assert_allclose(ret(x),x['rows'][:,:3].sum(1),atol=1.e-9)
            for ph,(l,h)in sections.items():
                if ph.isdigit()and k not in [*sel,*controls]:continue
                summary=a.stat(x,y,l,h)
                emit('metrics',key=k,id=allnames[k],cost=c,phase=ph,start=dates[l],until=dates[h],n=h-l,ref=b,
                   vsR=summary['multiple']/stats(hist(c,'R'),l,h)['multiple']-1,
                   vsB=summary['multiple']/stats(hist(c,'B'),l,h)['multiple']-1,**summary)
            if k in [*sel,*controls]:
                for i in range(N):
                    row=x['rows'][i];emit('ledger',key=k,cost=c,day=dates[i],end=dates[i+1],crypto=row[0],v7=row[1],
                        third=row[2],nav=x['nav'][i+1],gross=row[3],reserved=row[7],turn=x['turn'][i])
                if k in sel or k in ('R','B','07','10','06'):
                    lx=raw(c,k);sx=lx['book'][982:];ox=lx['order'][982:]
                    normal,bound=pressure28(lx,1.3,.45,.15)
                    emit('execution',cost=c,key=k,fee=sx[:,[14,16,17]].sum(),funding=sx[:,15].sum(),allocation=sx[:,16].sum(),
                        filled=ox[:,:,1].sum()/max(ox[:,:,0].sum(),1.e-10),maxStress=max(normal[982:]),stressHits=sum(normal[982:]>=1),overlap=sum(bound[982:]>=1),
                        firstHypeTarget=next((dates[CUT+i]for i,v in enumerate(lx['goal'][:,3])if v>1.e-10),''),
                        firstHypeInventory=next((dates[CUT+i]for i,v in enumerate(lx['core'][:,3])if v>1.e-10),''))
            if k not in allkeys:continue
            for unit in ['month','quarter']:
                inc=gains(x,y,unit)
                emit('concentration',cost=c,key=k,group=unit,**rb.concentration(inc))
                for label,v in inc.items():emit('contributions',cost=c,key=k,group=unit,label=label,gain=v,without=np.expm1(sum(inc.values())-v))
            if k in sel:
                exposure_groups(emit,x,y,c,k)
                for ref in (b,'R','B'):
                    for ph in ['full','post','pre']:
                        l,h=sections[ph]
                        emit('sleeveMatch',key=k,cost=c,ref=ref,phase=ph,**a.matched(x,hist(c,ref),l,h))
                full={dates[l]:float(sum(np.diff(np.log(x['nav']/y['nav']))[l:h]))for l,h in blocks}
                emit('concentration',cost=c,key=k,group='historic',**rb.concentration(full))
        if k in allkeys:
            adj=near(k)
            q=lambda n:all(stats(hist(c,n),LAUNCH,N)['calmar']>stats(hist(c,b),LAUNCH,N)['calmar']for c in COST)
            emit('ranking',key=k,id=allnames[k],parent=b,pre=lower(k,'pre'),post=lower(k),full=lower(k,'full'),eligible=int(qualify(k)),
                  adj=' '.join(adj),improved=sum(q(x)for x in adj),robust=sum(qualify(x) for x in adj),count=len(adj))
    roll_check(emit,sel)
    for method in ('rolling','expand'):
        for p in parents:
            for row in timeplan(p,method)[1]:emit('walkPlan',parent=p,**row)
    for n,table in tables.items():tab(T/(n+'.csv'),table)
    seal(T,selected=sel,n=len(allkeys))
if __name__=='__main__':
    try:analyze()
    except Exception as e:fail(T,e);raise

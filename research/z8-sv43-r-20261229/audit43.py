"""Audit the complete R comparison family. Uses the project's z2-robustness implementation."""
from run43b import *
from state43 import *
from lean43 import advance as lean_step,day as lean_day
from itertools import product
from collections import defaultdict
from tools.data_center.storage import atomic_write
import io,math
def csvsave(name,rows):
    b=io.StringIO();w=csv.DictWriter(b,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows);f=D/(name+'.csv')
    payload=b.getvalue().encode('utf-8-sig')
    if f.exists():assert f.read_bytes()==payload,f
    else:atomic_write(f,payload)
    print(name,len(rows),flush=True)
def structural():
    from support43_only import coverage
    coverage(csvsave)
    counter=defaultdict(int)
    for last,cold in [(None,0),('T',1),('T',2),('D',1),('D',2),('N',0),('N',1),('N',2),('L',0),('A1',0),('B',1),('B',2)]:
        for flags in product([False,True],repeat=8):
            x=dict(zip(['bull','above200','top','flip','above20','rising20','bubble'],flags))
            for draw in (.10,.1499,.15,.1999,.20,.3999,.40,.50):
                x['dd']=draw
                a=semi.risk('cool',x,flags[-1],last,cold)
                q='X' if last in ('L','B')else last
                b=step(x,flags[-1],q,cold,SPECS[E])
                assert a==b==lean_step(x,flags[-1],q,cold)
                counter[a[0]]+=1
    csvsave('boundaries',[dict(action=k,tests=v,errors=0)for k,v in sorted(counter.items())])
def common():
    s.verify(inside);s.verify(combo)
    assert s.verify(history)==read(inside/'protocol.json')['data_visibility']['inputs'][history.name]
    original=np.load(history/'family.npz')
    with (history/'pbo.csv').open(encoding='utf-8-sig')as f:
        previous=next(x['names'].split()for x in csv.DictReader(f)if x['scope']=='unique')
    assert len(previous)==638
    names=list(original['keys']); assert len(names)==663
    keys=[k for k in SPECS if k not in (E,REF)]
    ix=names.index(origin.KEY)
    table=defaultdict(list);raw={}
    for c in s.cost:
        y=load(afile(c,REF))
        with (official.BUNDLE/(c+'-v7.csv')).open(encoding='utf-8-sig')as t:records=list(csv.DictReader(t))
        assert [r['decision']for r in records]==ds[:-1]
        np.testing.assert_allclose(s.money(y)[:,1],[float(r['net_usdt'])for r in records],atol=1e-8)
        np.testing.assert_allclose(y['nav'][1:]/75000,[float(r['portfolio_index'])for r in records],atol=1e-10)
        np.testing.assert_allclose(original[c][:,ix],np.diff(y['nav'])/y['nav'][:-1],atol=1e-10)
        table['history'].append(dict(cost=c,strategy=official.ID,sleeve=official.SIGNALS[1],n=len(records),proof=sha(official.BUNDLE/(c+'-v7.csv')),source=sha(history/'family.npz')))
        rates=[]
        for k in SPECS:
            a=load(afile(c,k));x=a['nav'];b=y['nav']
            if k!=E:rates.append(np.diff(x)/x[:-1])
            for ph,l,h in s.spans:
                metrics=s.perf(a,y,l,h)
                base=s.perf(y,y,l,h)
                col=dict(key=k,cost=c,phase=ph,**metrics,dd_delta=metrics['dd']-base['dd'],cm_delta=metrics['calmar']-base['calmar'],
                    cash_only_change=metrics['reserveCash']/base['reserveCash']-1,
                    cash_only_cagr=metrics['reserveCash']**(365.25/((np.datetime64(ds[h])-np.datetime64(ds[l]))/np.timedelta64(1,'D')))-1)
                table['metrics'].append(col)
            for n,tail in product([126,252],[False,True]):
                wins=gate.windows(ds,x,b,n,tail)
                table['windows'].append(dict(key=k,cost=c,length=n,tail=int(tail),wins=wins['wins'],count=wins['count'],joint=sum(q['joint'] for q in wins['rows']),remainder=wins['remainder'],grade=wins['status']))
            effect=np.diff(np.log(x/b))
            gs={ds[l]:effect[l:h].sum()for l,h in s.old.blocks}
            for l,h in s.old.blocks:
                table['events'].append(dict(key=k,cost=c,start=ds[l],end=ds[h],effect=gs[ds[l]],net_if_excluded=np.expm1(effect.sum()-gs[ds[l]])))
            cut=gate.concentration(gs)
            pos=sorted([v for v in gs.values() if v>0],reverse=True)
            table['concentration'].append(dict(key=k,cost=c,**cut,ex1=np.expm1(effect.sum()-sum(pos[:1])),ex3=np.expm1(effect.sum()-sum(pos[:3])),residual=effect.sum()-sum(gs.values())))
            for yy in sorted(set(d[:4]for d in ds[1:])):
                mask=np.array([d[:4]==yy for d in ds[1:]])
                table['annual'].append(dict(key=k,cost=c,year=yy,n=int(mask.sum()),net=np.expm1(effect[mask].sum()),omit=np.expm1(effect[~mask].sum())))
        raw[c]=np.column_stack([original[c],*rates[1:]])
    allnames=names+keys
    valid=[names.index(n)for n in previous]
    for i in range(663,len(allnames)):
        if not any(all(np.allclose(raw[c][:,i],raw[c][:,j],atol=1e-11,rtol=1e-10)for c in s.cost)for j in valid):valid.append(i)
    samples={'local':[ix,*range(663,len(allnames))],'all':list(range(len(allnames))),'unique':valid}
    for label,slots in samples.items():
        mat={c:raw[c][:,slots]for c in s.cost}
        pool=[allnames[i]for i in slots]
        for blocks in [6,8]:
            r=gate.audit.pbo(mat,blocks,pool)
            table['pbo'].append(dict(scope=label,versions=len(slots),blocks=blocks,pbo=r['pbo'],ties=sum(row['rank_fraction']==.5 for row in r['splits']),folds=len(r['splits'])))
        for k in [origin.KEY,*keys]:
            if k not in pool:continue
            for c in s.cost:
                z=gate.dsr(mat[c],pool.index(k),len(pool))
                table['dsr'].append(dict(scope=label,versions=len(pool),key=k,cost=c,**z))
    for k,v in table.items():csvsave(k,v)
if __name__=='__main__':
    common()
    structural()


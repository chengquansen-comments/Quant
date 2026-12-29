"""Portable verification from the frozen paths. Python 3.10+, NumPy 1.26."""
from collections import defaultdict
from pathlib import Path
import sys, csv, json, io, hashlib, math
from datetime import date
import numpy as np
from state43 import *
D=Path(__file__).resolve().parent
root=D if (D/'inside2').is_dir() else D.parents[1]/'data/local/soxs_template/research/z8-sv43-r_20261229'
ins=root/'inside2';act=root/'combo';ext=root/'check'
costs=('main','stress')
def load(f):
    with np.load(f)as ar:return dict(ar)
def read(f):return json.loads(f.read_bytes())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(f):return list(csv.DictReader((D/(f+'.csv')).open(encoding='utf-8-sig')))
def emit(name,records,create):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(records[0]),lineterminator='\n')
    w.writeheader()
    for row in records:w.writerow({k:format(v,'.11g') if isinstance(v,(float,np.floating))else v for k,v in row.items()})
    data=buf.getvalue().encode('utf-8-sig');p=D/(name+'.csv')
    if create and not p.exists():
        with p.open('xb')as t:t.write(data)
    assert p.read_bytes()==data,name
    print(name,len(records))
def archive():
    if (D/'manifest.json').exists():
        for f,h in read(D/'manifest.json').items():
            p=D/f
            if not p.exists()and root!=D:
                p=root/f if f!='catalog/binding.json' else root.parents[1]/'backtest_catalog'/root.name/'binding.json'
            assert sha(p)==h,f
    assert read(root/'inside/failed_run.json')['protocol_sha256']==sha(root/'inside/protocol.json')
    for q in [ins,act,ext]:
        rec=read(q/'results.json');cfg=read(q/'protocol.json')
        assert rec['protocol_sha256']==sha(q/'protocol.json')
        for n,h in rec['artifacts_sha256'].items():assert sha(q/n)==h,n
        for n,h in cfg['data_visibility']['scripts'].items():
            if (D/n).exists():assert sha(D/n)==h,n
        assert cfg['variants']=={k:version(k)for k in SPECS}
    folder=root/'same47'
    record=read(folder/'results.json');cfg=read(folder/'protocol.json')
    assert sha(folder/'protocol.json')==record['protocol_sha256']
    assert record['results']['comparisons']==14
    for n,h in record['artifacts_sha256'].items():assert sha(folder/n)==h,n
    for n,h in cfg['data_visibility']['equality'].items():
        if (D/n).exists():assert sha(D/n)==h,n
    rc=list(csv.DictReader((folder/'same.csv').open(encoding='utf-8-sig')))
    assert len(rc)==14
    for row in rc:
        c,t=row['cost'],row['case'];v=load(folder/(c+'-'+t+'.npz'))
        assert int(row['errors'])==0 and row['order_hash']==str(v['order_hash'])and row['transfer_hash']==str(v['transfer_hash'])
        assert len(v['balances'])==int(row['n']) and int(v['layout'])==3
        if t in ('normal','early','delay'):
            b=load(ins/f'{c}-R.npz'if t=='normal'else ext/f'{c}-R_{t}.npz')
            for column,ref in [('exp','e'),('x','x'),('levels','gear'),('flow','flow'),('turn','turn')]:
                np.testing.assert_array_equal(v[column][-len(b[ref]):],b[ref])
    assert sum(int(x['tests'])for x in rows('boundaries'))==24576
def years(ds):return (date.fromisoformat(ds[-1])-date.fromisoformat(ds[0])).days/365.25
def perf(x,y,ds,cal=None):
    assert len(x)==len(y)==len(ds) and np.min(x)>0
    r=np.diff(x)/x[:-1];b=np.diff(y)/y[:-1]
    m=x[-1]/x[0];a=m**(1/years(ds))-1
    z=x if cal is None else cal;d=1-z/np.maximum.accumulate(z)
    peak=np.flatnonzero(d<1e-12);events=np.maximum.reduceat(d,peak)
    hi=max(1-x/np.maximum.accumulate(x))
    return dict(n=len(r),multiple=m,relative=m/(y[-1]/y[0])-1,cagr=a,dd=max(d),cm=a/hi if hi else None,
        dd20=sum(events>.20),days20=sum(d>=.20),underwater=max(np.diff(np.r_[peak,len(d)]))-1,
        tail=-np.sort(r)[:math.ceil(.05*len(r))].mean(),capture=r[b>0].sum()/b[b>0].sum(),
        sharpe=np.mean(r)*np.sqrt(252)/r.std(ddof=1),sortino=np.mean(r)*np.sqrt(252)/np.sqrt(np.mean(r.clip(max=0)**2)))
def compare(x,y,ds,cal=None,cal0=None):
    z=perf(x,y,ds,cal);b=perf(y,y,ds,cal0)
    return dict(relative=z['relative'],cagr=z['cagr'],dd=z['dd'],dd_delta=z['dd']-b['dd'],cm=z['cm'],cm_delta=z['cm']-b['cm'])
def leg(x):
    a=x['book'];legs=np.c_[a[:,1],a[:,2]-a[:,16],a[:,3]+a[:,16]]
    np.testing.assert_allclose(legs.sum(1)/75000,np.diff(x['nav'])/x['nav'][:-1],rtol=1.e-9,atol=1.e-9)
    return legs
def calc():
    met={(q['cost'],q['key']):q for q in rows('metrics') if q['phase']=='all'}
    table=defaultdict(list);tc=read(ext/'protocol.json')['parameters']['detail']
    groups=read(ins/'protocol.json')['parameters']['events']
    checks=tc['keys'];annual={};mins={};rob={}
    for c in costs:
        a0=load(ins/f'{c}-R.npz');r0=load(act/f'{c}-R.npz')
        ds=a0['dates'].tolist();assert len(ds)==1301 and ds[982]=='2025-09-05'
        x0=a0['x'][:,0];nav=r0['nav'];t=leg(r0)
        for k in SPECS:
            a=load(ins/f'{c}-{k}.npz');r=load(act/f'{c}-{k}.npz')
            if k==E:
                for layer,v,b in [('semi',a,a0),('combo',r,r0)]:
                    assert set(v)==set(b)and all(np.array_equal(v[n],b[n])for n in v)
                    table['same'].append(dict(layer=layer,cost=c,case='normal',fields=len(v),errors=0))
            m=met[c,k];q=perf(r['nav'],nav,ds,r['cal'])
            np.testing.assert_allclose([q['multiple'],q['relative'],q['cagr'],q['dd'],q['cm']],[float(m[f])for f in ['multiple','relative','cagr','dd','calmar']],rtol=1e-9,atol=1e-10)
            profit=leg(r);diff=(profit-t).sum(0)
            np.testing.assert_allclose(diff,[float(m[f])for f in ['crypto','v7','third']],atol=1e-7)
            z=a['x'];assert np.max(z[:,3:5])<=1.700001
            np.testing.assert_allclose(abs(a['e']).sum(1),z[:,2],atol=1e-10)
            x=z[:,0];u=perf(x,x0,ds);annual[c,k]=u
            table['sleeve'].append(dict(key=k,cost=c,**u,gross=z[:-1,2].mean(),outer_turn=sum(a['turn'])/years(ds),
                inner_turn=sum(a['flow'][:,0])/years(ds),inner_fee=sum(a['flow'][:,1]),external_fee=sum(z[1:,5]/x[:-1]),
                borrow=sum(z[1:,6]/x[:-1]),phase_changes=sum(a['phase'][:-1]!=a0['phase'][:-1]),position_changes=sum((abs(a['e'][:-1]-a0['e'][:-1])>1e-10).any(1)),
                v7_cash=profit[:,1].sum(),v7_delta=diff[1],crypto_delta=diff[0],third_delta=diff[2]))
            change=np.diff(np.log(r['nav']/nav))
            log=[change[l:h].sum()for l,h in groups]
            prev=[float(row['effect'])for row in rows('events')if row['key']==k and row['cost']==c]
            np.testing.assert_allclose(log,prev,atol=1e-11)
            for i,d in enumerate(ds[:-1]):
                if (a['phase'][i]!=a0['phase'][i]or a['symbol'][i]!=a0['symbol'][i]or not np.array_equal(a['size'][i],a0['size'][i])or a['gear'][i,0]!=a0['gear'][i,0]):
                    table['changes'].append(dict(key=k,cost=c,day=d,settle=ds[i+1],was=a0['phase'][i],now=a['phase'][i],old_target=a0['symbol'][i],new_target=a['symbol'][i],
                        old_weight=a0['size'][i,0],new_weight=a['size'][i,0],old_gear=a0['gear'][i,0],new_gear=a['gear'][i,0]))
        for t0 in ['delay','early','gauge']:
            b=load(ext/f'{c}-R_{t0}.npz')
            for k in [E,*checks]:
                a=load(ext/f'{c}-{k}_{t0}.npz')
                if k==E:
                    assert set(a)==set(b)and all(np.array_equal(a[n],b[n])for n in b)
                    table['same'].append(dict(layer='semi',cost=c,case=t0,fields=len(a),errors=0))
                table['semi_tests'].append(dict(cost=c,key=k,case=t0,**compare(a['x'][:,0],b['x'][:,0],a['dates'].tolist())))
        for k in checks:
            for case in ['normal',*tc['execution'][1:],'delay','gauge','match',*tc['omit'][k]]:
                a=load(act/f'{c}-{k}.npz');b=r0
                gap=scale=shrunk=None
                if case=='match':
                    info=read(ext/f'{c}-matching.json')[k];gap=info['gap'];scale=info['scale'];shrunk=info['scaled']
                    z=load(ext/f'match-{c}-{k}.npz')
                    if shrunk==k:a=z
                    else:b=z
                elif case!='normal':
                    a=load(ext/f'{case}-{c}-{k}.npz')
                    if case not in tc['omit'][k]:b=load(ext/f'{case}-{c}-R.npz')
                days=ds[-len(a['nav']):]
                v=compare(a['nav'],b['nav'],days,a['cal'],b['cal'])
                if case!='native':
                    delta=(leg(a)-leg(b)).sum(0)
                else:delta=[None]*3
                table['checks'].append(dict(cost=c,key=k,case=case,n=len(days)-1,**v,v7=delta[1],crypto=delta[0],third=delta[2],scaled=shrunk,scale=scale,gap=gap))
                rob[c,k,case]=v
        z=load(ext/f'walk-{c}-{K}.npz')['nav'];idx=504
        table['walk'].append(dict(cost=c,start=ds[idx],end=ds[-1],**compare(z[idx:],nav[idx:],ds[idx:])))
    for k,spec in SPECS.items():
        a,b=[met[c,k]for c in costs];floor=min(float(v['calmar']) for v in (a,b));mins[k]=floor
        preserve=all(float(t['relative'])>=-1e-12 and float(t['dd_delta'])<=1e-12 for t in (a,b))
        table['screen'].append(dict(id=version(k),items=15-spec[-1],semi_main=annual['main',k]['relative'],semi_stress=annual['stress',k]['relative'],
            main=a['relative'],stress=b['relative'],dd_main=a['dd'],dd_stress=b['dd'],lower_calmar=floor,
            keep=int(preserve),main_v7=a['v7'],stress_v7=b['v7'],change=spec[0],reentry=spec[1],monthly=int(spec[2]),gear=spec[3]))
    assert tc['target']==max([k for k in SPECS if SPECS[k][-1]],key=mins.get)
    assert sum(q['keep'] for q in table['screen'])==2
    table['screen'].sort(key=lambda q:-q['lower_calmar'])
    for k in checks:
        def both(t):return all(rob[c,k,t]['relative']>0 and rob[c,k,t]['cm_delta']>0 for c in costs)
        win=lambda n:all(x['grade']=='通过' for x in rows('windows')if x['key']==k and int(x['length'])==n)
        conc=[x for x in rows('concentration')if x['key']==k]
        neighbors=[n for n in NEAR if all(float(met[c,n]['cm_delta'])>1e-10 for c in costs)]
        checks0=dict(full=both('normal'),delay=both('delay'),matched=both('match') and all(abs(read(ext/f'{c}-matching.json')[k]['gap'])<=.001 for c in costs),
            w126=win(126),w252=win(252),pbo=all(float(z['pbo'])<=.2 for z in rows('pbo')),dsr=all(float(z['adjusted'])>=.95 for z in rows('dsr') if z['key']==k),
            concentration=all(int(z['positive'])>=5 and float(z['top1'])<=.30 and float(z['top3'])<=.60 for z in conc),
            best=both('bestmain')and both('beststress'),neighbors=len(neighbors)/len(NEAR)>=.70 if k==K else None,
            expanded=all(x['cm_delta']>0 and x['relative']>0 for x in table['walk']),forward=None)
        table['gates'].append(dict(key=k,**{g:('证据不足'if v is None else '通过' if v else '未通过') for g,v in checks0.items()},n_good=len(neighbors)if k==K else None,overall='未通过'if False in checks0.values()else '证据不足'))
    return table
if __name__=='__main__':
    archive()
    for name,records in calc().items():emit(name,records,'--tables'in sys.argv)
    print('verified')


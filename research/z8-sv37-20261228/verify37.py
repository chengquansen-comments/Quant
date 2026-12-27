"""Portable SV37–40 report calculations. No dynamic strategy imports."""
from pathlib import Path
import csv,io,json,math,hashlib,sys
from collections import Counter,defaultdict
import numpy as np
import core37
D=Path(__file__).resolve().parent
R=D if (D/'inside').is_dir() else D.parents[1]/'data/local/soxs_template/research/z8-sv37_20261228'
if not (D/'measure13.py').exists():sys.path.insert(0,str(D.with_name('z8-sv19-20261227')))
import measure13 as m
inside=R/'inside';portfolio=R/'portfolio'
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def encode(data):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(data[0]),lineterminator='\n')
    w.writeheader()
    w.writerows([{k:format(v,'.12g') if isinstance(v,(float,np.floating)) else v for k,v in row.items()}for row in data])
    return buf.getvalue().encode('utf8')
def save(table,create):
    for key,items in table.items():
        f=D/(key+'.csv')
        if create and not f.exists():
            with f.open('xb')as t:t.write(encode(items))
        assert f.read_bytes()==encode(items),key
        print(key,len(items))
def concentration(y,x,starts,ds):
    z=np.log(y/y[0])-np.log(x/x[0])
    step=np.array([z[b]-z[a]for a,b in starts])
    assert abs(sum(step)-z[-1])<1e-9
    pos=np.sort(step[step>1e-10])[::-1]
    denom=sum(pos)
    return dict(positive=len(pos),negative=int(sum(step< -1e-10)),loss=sum(step[step< -1e-10]),
        top1=pos[0]/denom if denom else None,top3=sum(pos[:3])/denom if denom else None,
        effective=1/sum((pos/denom)**2) if denom else None,ex1=np.expm1(z[-1]-sum(pos[:1])),
        ex3=np.expm1(z[-1]-sum(pos[:3])),best=ds[starts[step.argmax()][0]] if denom else '')
def read_paths(directory):
    aux,data=m.reader(directory)
    ds=aux['dates'].tolist()[-1301:];cfg=load(directory/'protocol.json')
    paths={}
    for (c,k,t),q in data.items():
        if directory==inside:
            nav=q['x'][-1301:,0];zeros=np.zeros(1300)
            q=dict(nav=nav,cal=nav,gross=np.c_[zeros,q['x'][-1301:-1,2],zeros],
                legs=np.c_[zeros,nav[1:]/nav[:-1]-1,zeros])
        paths[c,k,{'walk0':'walk','walk504':'roll'}.get(t,t)]=q
    return cfg,ds,paths
def name_prefix(directory):
    if directory.name in ('confirm','combined'):return 'late_'
    return 'recheck_' if directory.name in ('follow','linked')else ''
def part(directory):
    cfg,ds,data=read_paths(directory)
    extra=directory.name in ('follow','linked')
    name=name_prefix(directory)+('semi'if directory==inside else 'account')
    tab=defaultdict(list);groups=cfg['parameters']['events']
    def field(title):return tab[name+'_'+title]
    ref,earth,v=cfg['controls'];three=ref;primary=cfg['parameters']['primary']
    aux,raw=m.reader(directory)
    for (c,k,t),q in data.items():
        x=q['nav'];n=len(x)-1;dates=ds[-n-1:]
        ret=np.diff(x)/x[:-1]
        assert min(x)>0 and np.isfinite(x).all()
        np.testing.assert_allclose(ret,q['legs'].sum(1),atol=1e-9,rtol=1e-9)
        if t in ('normal','fixed','native','partial','stale','half','delay','feedLag','SOXX','SMH','confirm','early','thin','stuck','cross5','overlap'):
            meta=dict(cost=c,key=k,case=t)
            base=data.get((c,ref,t),data[c,ref,'normal'])
            perf=m.wealth(dates,x,base['nav'],q['cal'])
            years=(np.datetime64(dates[-1])-np.datetime64(dates[0]))/np.timedelta64(1,'D')/365.25
            if directory==inside:
                original=raw[c,k,t];level=original['x'][-1301:]
                assert max(level[:,3:5].max(0))<1.700001
                flow=original['flow'][-1300:];u=level[:,7]
                more=dict(turn_inner=sum(flow[:,0])/years,inner_fee=sum(flow[:,1]),rebalance_fee=sum(flow[:,5]),
                   outer_fee=sum(level[1:,5]/x[:-1]),borrow=sum(level[1:,6]/x[:-1]),peak_open=level[1:,3:5].max(),
                   turn_outer=sum(original['turn'][-1300:])/years if 'turn' in original else None,
                   total_order_records=int(original['orders'].item()) if 'orders'in original else None)
            else:
                more=dict(turn=sum(q['turn'])/years,avg_reserve=q['book'][:,0].mean(),transfer_fee=q['book'][:,10].sum(),
                  funding=q['fees'][:,1].sum(),peak=max(q['pressure']),over85=sum(q['pressure']>.85))
            field('metrics').append(dict(**meta,**perf,gross=q['gross'].sum(1).mean(),semi_gross=q['gross'][:,1].mean(),**more))
            for b in cfg['controls']:
                if (c,b,t)not in data and not(b==ref and t in ('SOXX','SMH')):continue
                y=data.get((c,b,t),data[c,b,'normal']);bn=y['nav']
                a=m.wealth(dates,x,bn,q['cal']);b0=m.wealth(dates,bn,bn,y['cal'])
                tgt=np.minimum(q['gross'].mean(0),y['gross'].mean(0))
                def matched(path):
                    mean=path['gross'].mean(0)
                    z=path['legs']@np.divide(tgt,mean,out=np.ones_like(tgt),where=mean>0)
                    return np.log1p(z).sum()
                diff=a['dd']-b0['dd']
                field('compare').append(dict(**meta,baseline=b,relative=a['relative'],cagr_delta=a['cagr']-b0['cagr'],dd=a['dd'],dd_delta=diff,
                    tail_delta=a['tail']-b0['tail'],matched=np.expm1(matched(q)-matched(y)),preserve=int(a['relative']>=-1e-9 and diff<=1e-9)))
                if t!='normal':continue
                field('concentration').append(dict(**meta,baseline=b,**concentration(x,bn,groups,ds)))
                if b!=three:continue
                delta=np.diff(np.log(x/bn));years0=np.array([v[:4]for v in dates[:-1]])
                for lab,sel in [('pre',np.array(dates[:-1])<'2025-09-05'),('post',np.array(dates[:-1])>='2025-09-05'),
                    *[(yr,years0==yr)for yr in sorted(set(years0))]]:
                    field('periods').append(dict(cost=c,key=k,baseline=b,period=lab,n=sum(sel),relative=np.expm1(sum(delta[sel]))))
            if t=='early':
                vec=raw[c,k,'early']['x'][:,0];oldx=raw[c,ref,'normal']['x'][:,0]
                dates0=aux['dates'].tolist()
                field('early').append(dict(cost=c,key=k,**m.wealth(dates0,vec,oldx)))
        if k==primary and (t=='normal'or t.startswith(('omit','year','remove3','walk','roll','drop'))):
            y=data[c,ref,'normal']['nav'];th=data[c,earth,'normal']['nav']
            field('removal').append(dict(cost=c,key=k,case=t,vs_three=x[-1]/x[0]/(y[-1]/y[0])-1 if len(x)==len(y)else None,
                vs_earth=x[-1]/x[0]/(th[-1]/th[0])-1 if len(x)==len(th)else None))
    return tab
def verify(directory):
    meta=load(directory/'results.json')
    assert sha(directory/'protocol.json')==meta['protocol_sha256']
    for f,h in meta['artifacts_sha256'].items():assert sha(directory/f)==h,f
    cfg,ds,data=read_paths(directory)
    p=cfg['parameters']['primary'];r=cfg['baseline']
    tag=name_prefix(directory)+('semi'if directory==inside else 'account')
    for c in ['main','stress']:
        z=np.log(data[c,p,'normal']['nav']/data[c,r,'normal']['nav'])
        actual=[z[b]-z[a] for a,b in cfg['parameters']['events']]
        logged=[float(x['log_effect'])for x in m.rows(HERE/(tag+'_rb_events.csv'))if x['cost']==c]
        np.testing.assert_allclose(actual,logged,atol=1e-9)
    save(part(directory),False)
HERE=D
def choose(extra):
    global inside,portfolio
    inside=R/['inside','follow','confirm'][extra]
    portfolio=R/['portfolio','linked','combined'][extra]
if __name__=='__main__':
    if len(sys.argv)>1:
        choose(2 if sys.argv[1] in ('confirm','combined') else sys.argv[1] in ('follow','linked'))
        save(part(R/sys.argv[1]),True)
    else:
        if (D/'manifest.json').exists():
            for f,h in load(D/'manifest.json').items():
                path=D/f
                if R!=D and not path.exists():
                    if f=='measure13.py':path=Path(m.__file__)
                    elif f=='catalog/binding.json':path=R.parents[1]/'backtest_catalog'/R.name/'binding.json'
                    else:path=R/f
                assert sha(path)==h,f
        for extra in range(3):
            choose(extra)
            for folder in [inside,portfolio]:verify(folder)
        import score37,check42
        save(check42.audit(),False)
        save(score37.audit(),False)
        print('verified')

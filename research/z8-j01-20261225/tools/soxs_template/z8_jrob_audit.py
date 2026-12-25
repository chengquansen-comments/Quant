"""Audit two sets of structural changes on the original J01 clock."""
from .z8_jrob_run import *
from . import z8_jrob_history as hist1,z8_jrob_cap_history as hist2,z8_jrob_cap_run as cap
def metric_sub(y,ds):return gate.engine.nav_stats(y[631:],ds[631:])['calmar']
def run(src,history):
    root,testdir,audit,primary,neighbors,refs=src.root,src.testdir,src.audit,src.primary,src.neighbors,src.refs
    focus=refs+primary
    native=root.with_name(root.name.replace('_2026','-native_2026'))
    audit.mkdir(exist_ok=True)
    p=read_json(testdir/'protocol.json')
    p.update(strategy_id='Z8.J-robust-'+root.name,data_visibility=dict(parent={s.name:verified(s)for s in [root,testdir,history.out,native]},code=digest(Path(__file__))))
    freeze(audit,p)
    h=read_json(history.out/'results.json')['results']
    pb=max(u['pbo']for u in h['pbo'].values())
    z=data(root,'metrics');cc=data(testdir,'contrast')
    full=np.load(root/'paths.npz');diag=np.load(testdir/'contrast.npz')
    ds=full['dates'].tolist();assert ds==diag['dates'].tolist()
    idx={(r['cost'],r['key'],r['scenario']):i for i,r in enumerate(z)}
    def path(c,k):return full['nav'][idx[c,k,'normal']]
    def val(c,k,n,sc='normal'):return float(z[idx[c,k,sc]][n])
    def better(c,k,r,sc='normal'):return val(c,k,'calmar',sc)>val(c,r,'calmar',sc)
    verdict={};summary=[];year=[];comp=[];credit=[]

    for c in cost:
        for k in focus:
            y=path(c,k);legs=full['legs'][idx[c,k,'normal']]
            np.testing.assert_allclose(legs.sum(1),np.diff(y),atol=1e-5,rtol=0)
            ci=next(i for i,m in enumerate(cc)if(m['cost'],m['key'],m['tag'])==(c,k,'cash'))
            z0=diag['nav'][ci];r0=np.diff(y)/y[:-1]
            contrib=(legs/y[:-1,None]*np.divide(np.log1p(r0),r0,out=np.ones_like(r0),where=r0!=0)[:,None]).sum(0)
            assert abs(sum(contrib)-np.log(y[-1]/y[0]))<1e-9
            credit.append(dict(key=k,cost=c,logCrypto=contrib[0],logV7=contrib[1],logThird=contrib[2],cash_cagr=float(cc[ci]['cagr']),vs_cash=y[-1]/z0[-1]-1))
            for yr in sorted({d[:4]for d in ds[1:]}):
                ix=[i for i,day in enumerate(ds[1:]) if day[:4]==yr]
                ret=lambda u:path(c,u)[ix[-1]+1]/path(c,u)[ix[0]]-1
                year.append(dict(cost=c,year=yr,key=k,full=ret(k),relative=(1+ret(k))/(1+ret(style))-1))
            for tag in sorted({m['tag']for m in cc if m['tag'].startswith('basket')}):
                a,b=[next(m for m in cc if (m['tag'],m['cost'],m['key'])==(tag,c,l))for l in (k,style)]
                comp.append(dict(cost=c,key=k,tag=tag,gain=float(a['cagr'])-float(b['cagr']),dd_delta=float(a['calendar_dd'])-float(b['calendar_dd']),calmar=float(a['calmar'])-float(b['calmar'])))
    for cand in primary:
        for ref in refs:
            tests={};win={};blocks={};om={};matched=[];walk=[];delay=[];large=[]
            for c in cost:
                y,b=[path(c,k)for k in (cand,ref)]
                d=np.log(y/b)
                events=blocks[c]={ds[i]:float(d[j]-d[i])for i,j in groups()}
                assert abs(sum(events.values())-d[-1])<1.e-8
                win[c]={f'{n}-{m}':gate.windows(ds,y,b,n,m=='tail')for n in (126,252)for m in ('head','tail')}
                g,f=[full['gross'][idx[c,k,'normal']] for k in (cand,ref)]
                ratio=min(g.mean(),f.mean())/max(g.mean(),f.mean())
                yy,bb=y,b
                if g.mean()>f.mean():yy=du.u.r.g.p.dyn.prior.scale(y,g,du.u.COST[c],ratio)[0]
                else:bb=du.u.r.g.p.dyn.prior.scale(b,f,du.u.COST[c],ratio)[0]
                metric=lambda n:gate.engine.nav_stats(n,ds)['calmar']
                matched.append(yy[-1]>bb[-1] and metric(yy)>metric(bb))
                delay.append(better(c,cand,ref,'delay') and val(c,cand,'cagr','delay')>val(c,ref,'cagr','delay'))
                gain=val(c,cand,'cagr')-val(c,ref,'cagr')
                save=val(c,ref,'calendar_dd')-val(c,cand,'calendar_dd')
                large.append((gain>=.2 and save>=0,gain>=0 and save>=.05))
                drop=[];om[c]={};roll={}
                for i,m in enumerate(cc):
                    tag=m['tag']
                    if m['cost']!=c or (not tag.startswith('walk') and m['key']!=cand):continue
                    nav=diag['nav'][i]
                    if tag.startswith(ref+'/'):
                        ids=[int(v)for v in tag.split('/')[1].split('-')]
                        if len(ids)==1:om[c][ds[groups()[ids[0]][0]]]=bool(metric(nav)>metric(b))
                        drop.append((ids,nav[-1]/b[-1]-1,metric(nav)-metric(b)))
                    if tag.startswith('walk'):
                        m1,m2=[gate.engine.nav_stats(u[631:],ds[631:])for u in (nav,b)]
                        roll[tag]=[(1+m1['total'])/(1+m2['total'])-1,m1['calmar']-m2['calmar']]
                walk.append(all(min(v)>0 for v in roll.values()) and min(roll['walk0'])>0 and metric_sub(y,ds)>metric_sub(b,ds) and y[-1]/y[631]>b[-1]/b[631])
                tests[c]=dict(drops=drop,roll=roll)
                summary.append(dict(key=cand,ref=ref,cost=c,gain=gain,saved=save,rel=y[-1]/b[-1]-1,match_ratio=ratio,matched=yy[-1]/bb[-1]-1,matched_calmar=metric(yy)-metric(bb),
                    after3=min((v for ids,v,diff in drop if len(ids)==3),default=None),walk=roll['walk0'][0],walk_calmar=roll['walk0'][1],
                    **gate.concentration(events),**{k:v['wins']for k,v in win[c].items()}))
            near=[all(better(c,k,ref)for c in cost)for k in neighbors[cand]]
            check=gate.decide(win,h['dsr'][cand],pb,near,all(matched),all(delay),all(better(c,cand,ref)for c in cost),complete=True,
                independent_events=blocks,omissions=om,walk_forward=all(walk),original_limits=any(all(x)for x in zip(*large)))
            verdict[cand+'#'+ref]=dict(check=check,tests=tests,windows=win,neighbors=near,omissions=om,events=blocks)
            print(cand,ref,check['status'])
    for n,v in [('summary',summary),('year',year),('replacements',comp),('credit',credit)]:rowsave(audit,n+'.csv',v)
    finish(audit,du.u.r.clean(dict(details=verdict,pbo=pb,forward=0)));print(verified(audit))
if __name__=='__main__':
    import sys
    run(cap,hist2) if 'cap' in sys.argv else run(__import__(__package__+'.z8_jrob_run',fromlist=['root']),hist1)

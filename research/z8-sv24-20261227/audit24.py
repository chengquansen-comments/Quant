"""Numerical checks for fill-level permissions, paths and contribution timing."""
from lens24 import *
import csv,io,json
from datetime import date
from collections import Counter
EPS=2e-11
def inspect_orders(z):
    """Reconcile every leg separately, without relying on event-day profitability."""
    log=json.loads(z['journal'].item())
    groups=defaultdict(list)
    for q in log:
        assert q['signal']<q['day']
        groups[q['leg'],q['episode']].append(q)
    result=[]
    for (leg,origin),group in groups.items():
        pilot=group[0]
        assert pilot['role']=='pilot' and not pilot['weekly']and not pilot['pending']
        assert pilot['adjusted']<=min(pilot['gap'],.25*pilot['credit'])+EPS
        paid=0.;pledge=None;pending=False;covered=False
        before=0.;follow=0.;weekly=None;stop=None;retries=0;prior=None
        for x in group:
            role=x['role']
            assert prior is None or x['signal']>=prior
            prior=x['day']
            assert abs(paid-x['paid'])<EPS,(x,paid)
            assert abs(abs(x['request'])-x['adjusted'])<EPS
            assert abs(x['fill'])<=x['adjusted']+EPS and x['request']*x['fill']>=0
            if role=='stop':
                assert x['adjusted']==0
                if not weekly:stop=x
                continue
            assert x['adjusted']<=x['gap']+EPS
            if role=='residual':
                retries+=1
                assert x['pending'] and pledge is not None
                assert paid+x['adjusted']<=pledge+EPS and x['adjusted']<=max(0.,x['budget']-paid)+EPS
                pending=bool(pending or x['weekly'])
            if role=='weekly':
                assert not weekly and not x['pending']and x['weekly']
                assert 0<paid and x['adjusted']<=max(0.,x['budget']-paid)+EPS
                if x['reason']=='reopen':
                    assert not x['original']and x['allowed'] and x['budget']>paid
                weekly=x;covered=x['budget']<=paid+1e-12
            if role in ('pilot','weekly'):pledge=paid+x['adjusted']
            if weekly:follow+=abs(x['fill'])
            else:before+=abs(x['fill'])
            paid+=abs(x['fill'])
            assert paid<=pledge+EPS
        if not before:status='miss'
        elif weekly:
            status=weekly['reason']
            assert follow<=max(0.,weekly['budget']-before)+EPS
        elif pending:status='pending_first'
        elif stop or group[-1]['role']=='residual' and group[-1]['status']=='NONE':status='stopped'
        else:status='incomplete'
        cap=weekly['budget']if weekly else None
        result.append(dict(leg=leg,signal=origin,day=pilot['day'],asset=pilot['asset'],outcome=status,
            pilot_request=pilot['adjusted'],pilot_fill=abs(pilot['fill']),early_total=before,prior_retries=retries,
            weekly_signal=weekly['signal']if weekly else '',weekly_day=weekly['day']if weekly else '',
            shadow=weekly['shadow']if weekly else None,cap=cap,live_gap=weekly['gap']if weekly else None,
            original=weekly['original']if weekly else None,weekly_request=weekly['adjusted']if weekly else 0.,
            weekly_fill=follow,unspent=max(0.,cap-paid) if weekly else None,
            already_over=max(0.,before-cap)if weekly else None,
            completion=(before+follow)/cap if cap else None,last=group[-1]['day']))
    return log,result

def summarize():
    aux,inside=m.reader(primary)
    cfg=m.read(primary/'protocol.json');b=cfg['baseline'];codes=cfg['variants']
    ds=aux['dates'][-1301:].tolist()
    tab=defaultdict(list)
    for (c,k,t),item in inside.items():
        if k not in codes or k==b or 'journal' not in item:continue
        log,episodes=inspect_orders(item)
        hist=Counter(q['outcome']for q in episodes)
        stats=dict(cost=c,key=k,case=t)
        ref=inside.get((c,b,t),inside[c,b,'normal'])
        val=item['x'][-1301:,0];u=ref['x'][-1301:,0]
        added=[e for e in episodes if e['weekly_request']>0]
        possible=[e for e in episodes if e['cap'] and e['cap']>1.e-12]
        tab['accounting'].append(dict(**stats,requests=len(episodes),days=len(set(e['signal']for e in episodes)),
            early_hit=sum(e['early_total']>0 for e in episodes),unfilled=hist['miss'],covered=hist['covered'],
            stopped=hist['stopped'],no_plan=hist['no_plan'],pending_first=hist['pending_first'],end_open=hist['incomplete'],
            weekly_ok=len(possible),weekly_requests=len(added),weekly_fill=sum(e['weekly_fill']>0 for e in added),
            reinstated=hist['reopen'],reinstated_fill=sum(e['outcome']=='reopen'and e['weekly_fill']>0 for e in episodes),
            restricted=hist['blocked'],over_positive=sum(e['already_over']>EPS for e in possible),
            prior_window=sum(x['role']=='residual'for x in log),plan_delta=len(json.loads(item['switches'].item())),
            relative=val[-1]/u[-1]-1))
        if t not in ('normal',*cfg['parameters']['cases']):continue
        for q in episodes:
            tab['episodes'].append(dict(**stats,**q))
            if q['outcome']=='reopen':tab['reinstated'].append(dict(**stats,**q))
        if t in ('normal','partial'):
            for q in log:tab['audit'].append(dict(**stats,**q))
        if t=='normal':tab['inside_concentration'].append(dict(**stats,**effects(val,u,cfg['parameters']['events'],ds)))
    return tab
def combine():
    dates,inside=m.reader(primary);aux,accounts=m.reader(combo)
    ds=aux['dates'].tolist();ids={d:i for i,d in enumerate(ds)}
    assert ds==dates['dates'][-1301:].tolist()
    meta=m.read(combo/'protocol.json');b,j=meta['controls'];map0=meta['variants']
    tab=defaultdict(list)
    for c in ('main','stress'):
        for key in meta['parameters']['sequence']:
            if 'SV24-'not in key:continue
            k=map0[key];p=accounts[c,key,'normal'];base=accounts[c,b,'normal']
            raw=inside[c,k,'normal']
            for comp in meta['parameters']['sequence']:
                if comp not in (j,b)and 'SV23-'not in comp:continue
                q=accounts[c,comp,'normal']
                change=pf.contributions(p)-pf.contributions(q)
                change0=change.sum(1);r1=raw['x'][-1301:,0];r0=inside[c,map0[comp],'normal']['x'][-1301:,0]
                assert np.isclose(np.expm1(change0.sum()),p['nav'][-1]/q['nav'][-1]-1,atol=1e-9)
                tab['versus'].append(dict(cost=c,key=key,reference=comp,relative=p['nav'][-1]/q['nav'][-1]-1,
                    inside=r1[-1]/r0[-1]-1,crypto=change[:,0].sum(),semiconductor=change[:,1].sum(),third=change[:,2].sum()))
            for sc in ('normal','lag','lag2','delay','partial','half','stale','SOXX','SMH','remove3_'+c,'walk0','walk504'):
                if (c,key,sc) not in accounts:continue
                trial=accounts[c,key,sc];ref=accounts.get((c,b,sc),base)
                early=inside[c,k,sc];ctrl=inside.get((c,map0[b],sc),inside[c,map0[b],'normal'])
                tab['timing'].append(dict(cost=c,key=key,case=sc,account=trial['nav'][-1]/ref['nav'][-1]-1,
                    inside=early['x'][-1,0]/ctrl['x'][-1,0]-1,own=trial['nav'][-1]/p['nav'][-1]-1))
            change=pf.contributions(p)-pf.contributions(base)
            log,eps=inspect_orders(raw)
            # Retrospective cohorts of non-overlapping early windows. Never used as signals.
            def iso(x):return date.fromisoformat(x).isocalendar()[:2]
            byweek=defaultdict(list)
            for e in eps:
                if e['early_total']:byweek[iso(e['day'])].append(e)
            end0=-1
            for week,group in sorted(byweek.items()):
                l=min(ids[e['day']]for e in group)-1
                h=l+1
                while h<len(ds)and iso(ds[h])==week:h+=1
                assert l>=end0
                end0=h
                censored=h==len(ds)
                h=min(h,len(ds)-1)
                ok=sum(bool(e['cap'] and e['cap']>0) for e in group)
                label='open'if censored else 'all'if ok==len(group)else 'none'if not ok else 'mixed'
                tab['cohorts'].append(dict(cost=c,key=key,first=ds[l+1],through=ds[h],n=h-l,legs=len(group),
                    matched=ok,status=label,semi_log=change[l:h,1].sum(),account_log=change[l:h].sum()))
            # An execution-day partition, not event causal PnL. Each shared day occurs once.
            tags=np.zeros(len(ds)-1,dtype=int)
            for e in eps:
                if not e['early_total']:continue
                i=ids[e['day']]-1
                j0=ids[e['weekly_day']]-1 if e['weekly_day'] else ids[e['last']]
                tags[i:j0]=np.maximum(tags[i:j0],1)
                if e['weekly_day']:tags[j0]=max(tags[j0],3 if e['outcome']=='reopen'else 2)
            for i,tag in enumerate(('other','early','week','reopen')):
                on=tags==i
                tab['windows'].append(dict(cost=c,key=key,period=tag,n=sum(on),account_log=change[on].sum(),semi_log=change[on,1].sum()))
            for e in sorted(set(q['weekly_day'] for q in eps if q['outcome']=='reopen')):
                l=ids[e]-1;h=min(l+5,len(ds)-1)
                for comp in [b,*[q for q in meta['parameters']['sequence']if 'SV23-'in q]]:
                    q=accounts[c,comp,'normal']
                    delta=np.log(p['nav']/q['nav'])
                    tab['follow'].append(dict(cost=c,key=key,comparison=comp,day=e,end=ds[h],n=h-l,relative=np.expm1(delta[h]-delta[l])))
    return tab
def encode(items):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(items[0]),lineterminator='\n')
    w.writeheader();w.writerows([{a:format(v,'.12g') if isinstance(v,(float,np.floating)) else v for a,v in q.items()} for q in items])
    return buf.getvalue().encode('utf8')
def check_or_write(create=False,parts=('inside','portfolio')):
    for kind,fn in [('inside',summarize),('portfolio',combine)]:
        if kind not in parts:continue
        for label,rr in fn().items():
            file=H/(label+'.csv')
            if create and not file.exists():
                with file.open('xb')as f:f.write(encode(rr))
            assert file.read_bytes()==encode(rr),label
            print(label,len(rr))
if __name__=='__main__':check_or_write(True,sys.argv[1:]or ('inside','portfolio'))

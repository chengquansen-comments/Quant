"""JF34P chronological and drop-one audit on the fixed 75k ledger."""
import sys
sys.setrecursionlimit(max(5000,sys.getrecursionlimit()))
from .z8_jf34p_run import *
from . import z8_jf34p_run as study,z8_j30_engine as prior30
mains=probe;angles=primary
variants=probe+[k for k in new if k not in probe];nearby=neighbors
def test(task):
    c,k,tag,change=task
    if tag.startswith('basket'):y=locally(chk.alt_run,engine=engine)(c,k,change)
    else:y=engine(c,k,schedule=change)
    return y.nav,y.calendar
def run():
    checks.mkdir(exist_ok=True)
    old_idx=inputs();ds=feeds29()
    a=data(runpath,'metrics')
    z=dict(np.load(runpath/'paths.npz'))
    index={(r['cost'],r['key'],r['scenario']):i for i,r in enumerate(a)}
    base={(c,k):{n:z[n][index[c,k,'normal']]for n in ('nav','cal','book')}for c,k in product(cost,variants)}
    perf=lambda v:gate.engine.nav_stats(v,ds)
    V=lambda c,k:base[c,k]['nav']
    metric=lambda v:perf(v)['calmar']
    schedules={};jobs=[];regions=groups();ev={};walklog=[]
    for k in angles:
        masks={(t,) for t in range(len(regions))}
        for c in cost:
            d=np.log(V(c,k)/V(c,j1))
            evt={ds[l]:float(d[h]-d[l])for l,h in regions}
            assert abs(sum(evt.values())-d[-1])<1.e-10
            ev[c,k]=evt
            best=sorted([i for i,v in enumerate(evt.values())if v>0],key=lambda i:-list(evt.values())[i])
            if best:masks.add(tuple(sorted(best[:3])))
        for mask in sorted(masks):
            sch={}
            for m in mask:
                l,r=regions[m];sch[l]=j1;sch[r]=k
            label='omit-'+'-'.join(map(str,mask))
            schedules[k+label]=sch;jobs.extend((c,k,label,sch) for c in cost)
        for yr in sorted({v[:4]for v in ds[:-1]}):
            t=[i for i,u in enumerate(ds[:-1])if u[:4]==yr]
            sch={min(t):j1,max(t)+1:k}
            schedules[k+yr]=sch;jobs.extend((c,k,'year'+yr,sch) for c in cost)
        alt_masks=set()
        for c in cost:
            d=np.log(V(c,k)/V(c,up))
            gains=[d[h]-d[l]for l,h in regions]
            best=sorted([i for i,v in enumerate(gains)if v>0],key=lambda i:-gains[i])
            for count in (1,3):
                if len(best)>=count:alt_masks.add(tuple(sorted(best[:count])))
        for mask in sorted(alt_masks):
            sch={}
            for m in mask:
                l,r=regions[m];sch[l]=up;sch[r]=k
            label='upomit-'+'-'.join(map(str,mask))
            schedules[k+label]=sch;jobs.extend((c,k,label,sch) for c in cost)
    for length in (0,504):
        plan={}
        for i in range(631,len(ds)-1,126):
            low=max(126,i-1-length)if length else 126
            def score(k):return min(gate.engine.nav_stats(V(c,k)[low:i],ds[low:i])['calmar']for c in cost)
            plan[i]=max(mains,key=score)
            walklog.append(dict(train=length,first=ds[low],last=ds[i-1],start=ds[i],end=ds[min(i+126,len(ds)-1)],key=plan[i]))
        label='walk'+str(length);schedules[label]=plan;jobs.extend((c,j1,label,plan)for c in cost)
    for items in [(0,),(1,),(2,),(3,),(0,1,2,3)]:
        jobs.extend((c,k,'basket'+'+'.join(chk.cross.repl[j]for j in items),items)for c,k in product(cost,mains))
    p=read_json(runpath/'protocol.json')
    p.update(strategy_id='Z8.JF34P-robust',capital=75000,data_visibility=dict(source=verified(runpath),earlier=verified(root),script=digest(Path(__file__)),lib=digest(Path(chk.__file__)),alt=verify(transfers.out)),
        variants={j1:spec[j1],up:source.specs[up],**specs})
    p['parameters'].update(schedules=json.loads(json.dumps(schedules)),walk=walklog)
    freeze(checks,p);rowsave(checks,'walk.csv',walklog)
    print('scheduled',len(jobs),flush=True)
    paths=[]
    with ProcessPoolExecutor(3,initializer=boot,initargs=(state(),))as pool:
        for i,v in enumerate(pool.map(test,jobs)):
            paths.append(v)
            if i%20==0:print(i+1,len(jobs),flush=True)
    store(checks/'nav.npz',dates=ds,nav=np.stack([r[0]for r in paths]),cal=np.stack([r[1]for r in paths]))
    raw=[];omissions={};walk={}
    for (c,k,tag,_),(v,cal) in zip(jobs,paths):
        m=perf(v);b=V(c,j1);bb=metric(b)
        start=631 if tag.startswith('walk') else 0
        a0,b0=[gate.engine.nav_stats(t[start:],ds[start:]) for t in (v,b)]
        up0=gate.engine.nav_stats(V(c,up)[start:],ds[start:])
        row=dict(vs_up=(1+a0['total'])/(1+up0['total'])-1,calmar_up=a0['calmar']-up0['calmar'],cost=c,key=k,tag=tag,calmar=m['calmar'],dd=max(1-cal/np.maximum.accumulate(cal)),end=v[-1],relative=(1+a0['total'])/(1+b0['total'])-1,delta_calmar=a0['calmar']-b0['calmar'])
        raw.append(row)
        if tag.startswith('omit-') and len(tag.split('-'))==2:
            n=int(tag.split('-')[1]);omissions[c,k,ds[regions[n][0]]]=bool(metric(v)>bb and v[-1]>b[-1])
        if tag.startswith('walk'):walk[c,tag]=min(row['relative'],row['delta_calmar'])>1.e-10
    rowsave(checks,'withdrawals.csv',raw)
    matrices={c:np.stack([np.diff(V(c,k))/V(c,k)[:-1]for k in variants],1)for c in cost}
    pb={};res={};diagnostic=[];windows=[];cases0=[]
    for name,ks,start in [('all',variants,0),('warm',variants,126),('primary',mains,0)]:
        mat={c:matrices[c][start:,:len(ks)]for c in cost}
        for n in [6,8]:
            q=gate.audit.pbo(mat,n,ks)
            q['ties']=sum(v['rank_fraction']==.5 for v in q['splits'])
            pb[name+str(n)]=q
    keys=variants+[h for h in prior30.variants if h!=j1]+study34.new+prior44.new+prev54.new+[t for t in source.new if t!=up]+prior5.new+priorT.new+oldD.new+main33.new;assert len(set(keys))==len(keys)==207
    verified(frozen33.runpath)
    ix33={(r['cost'],r['key']):i for i,r in enumerate(data(frozen33.runpath,'metrics')) if r['scenario']=='normal'}
    with np.load(frozen33.runpath/'paths.npz')as old:
        assert old['dates'].tolist()==ds
        nav33=old['nav']
    verified(dRun.runpath)
    ixd={(r['cost'],r['key']):i for i,r in enumerate(data(dRun.runpath,'metrics'))if r['scenario']=='normal'}
    with np.load(dRun.runpath/'paths.npz')as old:
        assert old['dates'].tolist()==ds
        navd=old['nav']
    verified(oldT.runpath)
    ixt={(r['cost'],r['key']):i for i,r in enumerate(data(oldT.runpath,'metrics')) if r['scenario']=='normal'}
    with np.load(oldT.runpath/'paths.npz')as old:
        assert old['dates'].tolist()==ds
        navt=old['nav']
    verified(old5.runpath)
    ix5={(r['cost'],r['key']):i for i,r in enumerate(data(old5.runpath,'metrics')) if r['scenario']=='normal'}
    with np.load(old5.runpath/'paths.npz')as old:
        assert old['dates'].tolist()==ds
        nav5=old['nav']
    verified(earlier.runpath)
    ixv={(r['cost'],r['key']):i for i,r in enumerate(data(earlier.runpath,'metrics')) if r['scenario']=='normal'}
    with np.load(earlier.runpath/'paths.npz')as old:
        assert old['dates'].tolist()==ds
        navv=old['nav']
    verified(prev54.runpath)
    ix54={(r['cost'],r['key']):i for i,r in enumerate(data(prev54.runpath,'metrics')) if r['scenario']=='normal'}
    with np.load(prev54.runpath/'paths.npz')as old:
        assert old['dates'].tolist()==ds
        nav54=old['nav']
    verified(prior44.runpath)
    ix44={(r['cost'],r['key']):i for i,r in enumerate(data(prior44.runpath,'metrics')) if r['scenario']=='normal'}
    with np.load(prior44.runpath/'paths.npz')as old:
        assert old['dates'].tolist()==ds
        nav44=old['nav']
    verified(study34.runpath)
    ix34={(r['cost'],r['key']):i for i,r in enumerate(data(study34.runpath,'metrics')) if r['scenario']=='normal'}
    with np.load(study34.runpath/'paths.npz')as old:
        assert old['dates'].tolist()==ds
        nav34=old['nav']
    joint={}
    for c in cost:
        def returns(k):
            if k in main33.new:
                a=nav33[ix33[c,k]];return np.diff(a)/a[:-1]
            if k in oldD.new:
                a=navd[ixd[c,k]];return np.diff(a)/a[:-1]
            if k in priorT.new:
                a=navt[ixt[c,k]];return np.diff(a)/a[:-1]
            if k in prior5.new:
                a=nav5[ix5[c,k]];return np.diff(a)/a[:-1]
            if k in source.new:
                a=navv[ixv[c,k]];return np.diff(a)/a[:-1]
            if k in prev54.new:
                a=nav54[ix54[c,k]];return np.diff(a)/a[:-1]
            if k in prior44.new:
                a=nav44[ix44[c,k]];return np.diff(a)/a[:-1]
            if k in study34.new:
                a=nav34[ix34[c,k]];return np.diff(a)/a[:-1]
            a=books(old_idx,75000,c,k)['nav'];return np.diff(a)/a[:-1]
        joint[c]=np.column_stack([matrices[c]]+[returns(h)for h in keys[len(variants):]])
    for n in [6,8]:pb['combined'+str(n)]=gate.audit.pbo(joint,n,keys)
    rowsave(checks,'family.csv',[dict(index=i,key=k) for i,k in enumerate(keys)])
    against_up=[]
    for k in angles:
        d={};dsr={};trial={};om={};timing=[];matched=[];full0=[];large=[];wf=[];blocks0={}
        near=[all(metric(V(c,h))>metric(V(c,j1))+1.e-10 for c in cost)for h in nearby[k]]
        for c in cost:
            y,b=V(c,k),V(c,j1)
            full0.append(metric(y)>metric(b)+1.e-10)
            late,lb=[z['nav'][index[c,h,'delay']] for h in (k,j1)]
            timing.append(metric(late)>metric(lb) and late[-1]>lb[-1])
            g,f=[base[c,h]['book'][:,8]/75000 for h in (k,j1)]
            ratio=min(g.mean(),f.mean())/max(g.mean(),f.mean())
            yy,bb=y,b
            if g.mean()>f.mean():yy=du.u.r.g.p.dyn.prior.scale(y,np.r_[g[0],g],du.u.COST[c],ratio)[0]
            else:bb=du.u.r.g.p.dyn.prior.scale(b,np.r_[f[0],f],du.u.COST[c],ratio)[0]
            matched.append(metric(yy)>metric(bb)and yy[-1]>bb[-1])
            other=V(c,up)
            aa=base[c,up]['book'][:,8]/size
            mi=min(aa.mean(),g.mean())/max(aa.mean(),g.mean())
            yy2,bb2=y,other
            if g.mean()>aa.mean():yy2=du.u.r.g.p.dyn.prior.scale(y,np.r_[g[0],g],du.u.COST[c],mi)[0]
            else:bb2=du.u.r.g.p.dyn.prior.scale(other,np.r_[aa[0],aa],du.u.COST[c],mi)[0]
            d0=np.log(y/other);diff={ds[l]:float(d0[h]-d0[l])for l,h in regions}
            t2=[t for t in raw if t['cost']==c and t['key']==k and t['tag'].startswith('upomit-')]
            def omitted(n):return min([t['vs_up']for t in t2 if t['tag'].count('-')==n],default=None)
            ll=z['nav'][index[c,up,'delay']]
            against_up.append(dict(cost=c,key=k,rel=y[-1]/other[-1]-1,calmar=metric(y)-metric(other),matched=yy2[-1]/bb2[-1]-1,
               matched_calmar=metric(yy2)-metric(bb2),delay=late[-1]/ll[-1]-1,delay_calmar=metric(late)-metric(ll),
               near=sum(all(metric(V(t,h))>metric(V(t,up))+1.e-10 for t in cost)for h in nearby[k]),after1=omitted(1),after3=omitted(3),**gate.concentration(diff)))
            dd=lambda h:max(1-base[c,h]['cal']/np.maximum.accumulate(base[c,h]['cal']))
            gain=perf(y)['cagr']-perf(b)['cagr'];saved=dd(j1)-dd(k)
            large.append((gain>=.20 and saved>=0,gain>=0 and saved>=.05))
            blocks0[c]=ev[c,k]
            d[c]={f'{n}-{side}':gate.windows(ds,y,b,n,side=='tail')for n in (126,252)for side in ('head','tail')}
            dsr[c]=gate.dsr(joint[c],keys.index(k),len(keys))
            trial[c]=gate.dsr(joint[c],keys.index(k),2808)
            om[c]={v:omissions[c,k,v]for v in ev[c,k]}
            mine,ref=[gate.engine.nav_stats(t[631:],ds[631:]) for t in (y,b)]
            wf.append(mine['total']>ref['total'] and mine['calmar']>ref['calmar'] and all(walk[c,'walk'+str(t)]for t in [0,504]))
            tt=[r for r in raw if r['key']==k and r['cost']==c and r['tag'].startswith('omit')and len(r['tag'].split('-'))==4]
            for n in [63,126]:
                x=blocks(np.diff(np.log(y/b)),n,np.random.default_rng(34036))
                cases0.append(dict(key=k,cost=c,n=n,positive=np.mean(x>1.e-10),p05=np.quantile(x,.05),p95=np.quantile(x,.95)))
            diagnostic.append(dict(key=k,cost=c,rel=y[-1]/b[-1]-1,matched=yy[-1]/bb[-1]-1,match_mult=ratio,matched_calmar=metric(yy)-metric(bb),
                delay=late[-1]/lb[-1]-1,near=sum(near),after3=min([r['relative']for r in tt],default=None),dsr=dsr[c]['adjusted'],dsr2808=trial[c]['adjusted'],**gate.concentration(ev[c,k]),**{a:w['wins']for a,w in d[c].items()}))
        check=gate.decide(d,dsr,max(t['pbo']for t in pb.values()),near,all(matched),all(timing),all(full0),complete=True,independent_events=blocks0,omissions=om,walk_forward=all(wf),original_limits=any(all(t) for t in zip(*large)))
        res[k]=dict(local=check,adjacent=near,dsr=dsr,sensitivity=trial,events=blocks0,omissions=om,windows=d)
    rowsave(checks,'vs_up.csv',against_up)
    rowsave(checks,'summary.csv',diagnostic);rowsave(checks,'blocks.csv',cases0)
    finish(checks,du.u.r.clean(dict(pbo=pb,diagnostics=res,complete_historical_search=False,forward=0)))
    print(verified(checks))
def feeds29():
    return read_json(du.signal.sleeves/'ledger.json')['main']['dates']
if __name__=='__main__':run()

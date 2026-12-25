"""Out-of-sample diagnostics for fixed scale. All switches replay actual quantities."""
from .z8_j30_run import *
from . import z8_j30_run as full
from .z8_j17_evidence import blocks
def inputs():
    verified(root)
    rows=data(root,'paths')
    for r in rows:assert digest(path_no(int(r['i'])))==r['sha256']
    return {(int(r['size']),r['cost'],r['key'],r['scenario']):int(r['i'])for r in rows}
def books(idx,size,c,k,t='normal'):
    with np.load(path_no(idx[size,c,k,t])) as z:return dict(z)
def test(task):
    c,k,tag,change=task
    if tag.startswith('basket'):
        fn=lambda c,k,alt:run_engine(c,k,75000,alt=alt)
        y=locally(chk.alt_run,engine=fn)(c,k,change)
    else:y=run_engine(c,k,75000,schedule=change)
    return y.nav,y.calendar
def run():
    review.mkdir(exist_ok=True)
    idx=inputs();ds=feeds29()
    base={(c,k):books(idx,75000,c,k)for c,k in product(cost,variants)}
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
    p=read_json(root/'protocol.json')
    p.update(strategy_id='Z8.J30-robust',capital=75000,data_visibility=dict(source=verified(root),script=digest(Path(__file__)),lib=digest(Path(chk.__file__)),alt=verify(transfers.out)),
        variants={k:spec[k]for k in variants})
    p['parameters'].update(schedules=json.loads(json.dumps(schedules)),walk=walklog)
    freeze(review,p);rowsave(review,'walk.csv',walklog)
    print('scheduled',len(jobs),flush=True)
    paths=[]
    with ProcessPoolExecutor(6,initializer=boot,initargs=(prepare(),))as pool:
        for i,v in enumerate(pool.map(test,jobs)):
            paths.append(v)
            if i%20==0:print(i+1,len(jobs),flush=True)
    store(review/'nav.npz',dates=ds,nav=np.stack([r[0]for r in paths]),cal=np.stack([r[1]for r in paths]))
    raw=[];omissions={};walk={}
    for (c,k,tag,_),(v,cal) in zip(jobs,paths):
        m=perf(v);b=V(c,j1);bb=metric(b)
        start=631 if tag.startswith('walk') else 0
        a0,b0=[gate.engine.nav_stats(t[start:],ds[start:]) for t in (v,b)]
        row=dict(cost=c,key=k,tag=tag,calmar=m['calmar'],dd=max(1-cal/np.maximum.accumulate(cal)),end=v[-1],relative=(1+a0['total'])/(1+b0['total'])-1,delta_calmar=a0['calmar']-b0['calmar'])
        raw.append(row)
        if tag.startswith('omit-') and len(tag.split('-'))==2:
            n=int(tag.split('-')[1]);omissions[c,k,ds[regions[n][0]]]=bool(metric(v)>bb and v[-1]>b[-1])
        if tag.startswith('walk'):walk[c,tag]=min(row['relative'],row['delta_calmar'])>1.e-10
    rowsave(review,'withdrawals.csv',raw)
    matrices={c:np.stack([np.diff(V(c,k))/V(c,k)[:-1]for k in variants],1)for c in cost}
    pb={};res={};diagnostic=[];windows=[];cases0=[]
    for name,ks,start in [('all',variants,0),('warm',variants,126),('primary',mains,0)]:
        mat={c:matrices[c][start:,:len(ks)]for c in cost}
        for n in [6,8]:
            q=gate.audit.pbo(mat,n,ks)
            q['ties']=sum(v['rank_fraction']==.5 for v in q['splits'])
            pb[name+str(n)]=q
    for size in sizes:
        for k,c in product(angles,cost):
            y,b=[books(idx,size,c,h)['nav'] for h in [k,j1]]
            win={f'{n}-{side}':gate.windows(ds,y,b,n,side=='tail')for n in (126,252)for side in ('head','tail')}
            windows.append(dict(size=size,cost=c,key=k,**{a:w['wins']for a,w in win.items()}))
    rowsave(review,'scale_windows.csv',windows)
    for k in angles:
        d={};dsr={};trial={};om={};timing=[];matched=[];full0=[];large=[];wf=[];blocks0={}
        near=[all(metric(V(c,h))>metric(V(c,j1))+1.e-10 for c in cost)for h in nearby[k]]
        for c in cost:
            y,b=V(c,k),V(c,j1)
            full0.append(metric(y)>metric(b)+1.e-10)
            late,lb=[books(idx,75000,c,h,'delay')['nav'] for h in (k,j1)]
            timing.append(metric(late)>metric(lb) and late[-1]>lb[-1])
            g,f=[base[c,h]['book'][:,8]/75000 for h in (k,j1)]
            ratio=min(g.mean(),f.mean())/max(g.mean(),f.mean())
            yy,bb=y,b
            if g.mean()>f.mean():yy=du.u.r.g.p.dyn.prior.scale(y,np.r_[g[0],g],du.u.COST[c],ratio)[0]
            else:bb=du.u.r.g.p.dyn.prior.scale(b,np.r_[f[0],f],du.u.COST[c],ratio)[0]
            matched.append(metric(yy)>metric(bb)and yy[-1]>bb[-1])
            dd=lambda h:max(1-base[c,h]['cal']/np.maximum.accumulate(base[c,h]['cal']))
            gain=perf(y)['cagr']-perf(b)['cagr'];saved=dd(j1)-dd(k)
            large.append((gain>=.20 and saved>=0,gain>=0 and saved>=.05))
            blocks0[c]=ev[c,k]
            d[c]={f'{n}-{side}':gate.windows(ds,y,b,n,side=='tail')for n in (126,252)for side in ('head','tail')}
            dsr[c]=gate.dsr(matrices[c],variants.index(k),len(variants))
            trial[c]=gate.dsr(matrices[c],variants.index(k),2611)
            om[c]={v:omissions[c,k,v]for v in ev[c,k]}
            mine,ref=[gate.engine.nav_stats(t[631:],ds[631:]) for t in (y,b)]
            wf.append(mine['total']>ref['total'] and mine['calmar']>ref['calmar'] and all(walk[c,'walk'+str(t)]for t in [0,504]))
            tt=[r for r in raw if r['key']==k and r['cost']==c and r['tag'].startswith('omit')and len(r['tag'].split('-'))==4]
            for n in [63,126]:
                x=blocks(np.diff(np.log(y/b)),n,np.random.default_rng(31075))
                cases0.append(dict(key=k,cost=c,n=n,positive=np.mean(x>1.e-10),p05=np.quantile(x,.05),p95=np.quantile(x,.95)))
            diagnostic.append(dict(key=k,cost=c,rel=y[-1]/b[-1]-1,matched=yy[-1]/bb[-1]-1,match_mult=ratio,matched_calmar=metric(yy)-metric(bb),
                delay=late[-1]/lb[-1]-1,near=sum(near),after3=min([r['relative']for r in tt],default=None),dsr=dsr[c]['adjusted'],dsr2611=trial[c]['adjusted'],**gate.concentration(ev[c,k]),**{a:w['wins']for a,w in d[c].items()}))
        check=gate.decide(d,dsr,max(t['pbo']for t in pb.values()),near,all(matched),all(timing),all(full0),complete=True,independent_events=blocks0,omissions=om,walk_forward=all(wf),original_limits=any(all(t) for t in zip(*large)))
        res[k]=dict(local=check,adjacent=near,dsr=dsr,sensitivity=trial,events=blocks0,omissions=om,windows=d)
    rowsave(review,'summary.csv',diagnostic);rowsave(review,'blocks.csv',cases0)
    finish(review,du.u.r.clean(dict(pbo=pb,diagnostics=res,complete_historical_search=False,forward=0)))
    print(verified(review))
def feeds29():
    return read_json(du.signal.sleeves/'ledger.json')['main']['dates']
if __name__=='__main__':run()

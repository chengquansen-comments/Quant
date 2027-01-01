"""Off, perturb and reselect at frozen decision times. Simulations retain actual trade feedback."""
from .z8_mub_base import *
priorChecks=ua.home/'17b-check150'
def paths():
    folds=[];runs=[];mapping={}
    for k in focus:
        mp={};mapping[k]=mp
        for tag in ('low','high'):mp[tag]=dict(factor=.8 if tag=='low'else 1.2,off=[])
        for c in costs:
            d=np.diff(np.log(normal(c,k,'raw')['nav']/normal(c,B,'raw')['nav']))
            ev=sorted([(i,r)for i,r in breaks if i>=cut and sum(d[i:r])>1.e-10],key=lambda v:-sum(d[slice(*v)]))
            for n in (1,3):
                if len(ev)>=n:mp['remove'+str(n)+'-'+c]=dict(factor=1.,off=ev[:n])
        for method in ['roll','expand']:
            off=[(0,train)]
            for i in range(train,N,126):
                first=cut if method=='expand'else i-525
                end=i-21;h=min(i+126,N)
                def cm(key,c):
                    x=normal(c,key,'raw')['nav'][first:end+1]
                    return ((x[-1]/x[0])**(365.25/(days[end]-days[first]))-1.)/max(1.e-10,max(1.-x/np.maximum.accumulate(x)))
                score={key:min(cm(key,c)for c in costs)for key in [B,k]}
                choice=k if score[k]>score[B]else B
                if choice==B:off.append((i,h))
                folds.append(dict(key=k,method=method,first=dates[first],lock=dates[end],decision=dates[i],last=dates[h],n=h-i,choice=choice,model=score[k],formal=score[B]))
            mp[method]=dict(factor=1.,off=off)
        seen={}
        for tag,cfg in mp.items():
            sig=tuple(cfg['off']),cfg['factor']
            prior=''
            if k==O and tag not in ('roll','expand'):
                v=read(priorChecks/'protocol.json')['parameters']['detail']
                prev=tag if tag in ['low','high']else 'remove-'+B+'-'+tag.split('-')[-1]+tag[6]
                prior=v['paths'][prev]
                if prev.startswith('remove'):assert v['replay'][prev]['segments']==[list(t)for t in cfg['off']]
            if sig not in seen:
                seen[sig]=k+'-'+tag
                for c in costs:runs.append((k,tag,c,cfg,prior))
            cfg['source']=seen[sig];cfg['archive']=prior
    return mapping,folds,runs
def worker(item):
    k,tag,c,cfg,prior=item;factor=cfg['factor']
    if prior:x=load(fp(priorChecks,c,prior))
    else:
        seq=[k]*(N+1)
        for i,r in cfg['off']:seq[i:r]=[B]*(r-i)
        seq[-1]=seq[-2]
        if all(v==B for v in seq):x=normal(c,B,'raw')
        else:x,_=hosts[k].sim(c,k,minute=False,route=seq,strength=factor)
        if factor==1.:
            last=next((i for i in range(cut,N)if seq[i]!=seq[cut]),N)
            ref=normal(c,seq[cut],'raw')['nav']
            np.testing.assert_allclose(x['nav'][:last+1],ref[:last+1],atol=1.e-9,rtol=1.e-10)
    z.store(fp(checkB,c,cfg['source']),**{f:x[f] for f in ('nav','cal','turn','rows','goal')})
    print(k,tag,c,'archive'if prior else 'ok',flush=True)
def run():
    if sealed(checkB):return
    assert sealed(planB)
    mapping,folds,jobs=paths()
    freeze(checkB,[planB,priorChecks],dict(decisions=mapping,walk=folds,scope='原倍率撤去对正式最有利的执行区段，按主压分别选段再在两成本重放，另做0.8与1.2强度扰动。滚动504期和扩展均隔21期，每126期各候选和正式独立二选一，比较训练段较低双成本Calmar，平局正式优先。原时序持仓和调拨不断档。MS212O已重放的同一反事实直接核验。'))
    try:
        csvout(checkB,'walk',folds)
        with ProcessPoolExecutor(int(os.getenv('MUB_N','4')))as pool:list(pool.map(worker,jobs))
        rows=[]
        for k in focus:
            for tag,v in mapping[k].items():
                for c in costs:
                    x=load(fp(checkB,c,v['source']));b=normal(c,B,'raw')
                    for ph in ['actual','late','post','dual','native94']:
                        l,r=phases[ph]
                        rows.append(dict(key=k,cost=c,case=tag,phase=ph,source=v['source'],**a.metric(x,b,l,r)))
        csvout(checkB,'checks',rows);end(checkB,paths=len(jobs))
    except Exception:fail(checkB);raise
if __name__=='__main__':run()
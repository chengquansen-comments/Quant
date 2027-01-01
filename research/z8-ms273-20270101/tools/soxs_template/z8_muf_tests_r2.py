"""Off, perturb and reselect at frozen decision times. Simulations retain actual trade feedback."""
from .z8_muf_fit_r1 import *
testsC=home/'08b-checks'
failedTest=home/'08-checks'
from . import z8_muf_model as m0
extra.update({k+'-high':'Z8.MS232-'+k+'-high@0.1.2'for k in ('229D','231J','232L')})
normal=book
originalSim=sim
def capped(key,base,granted,energy,room,profitable,factor):
    # Preserve the baseline 1.0 for a 120% perturbation. The unit-strength policies are unchanged.
    out=granted.copy()
    if key in ('229D','231J','232L'):
        bad=np.clip(-np.maximum(energy[0],energy[1]),0.,1.)
        out-=np.minimum(.05*factor,np.maximum(0.,out-1.)*np.minimum(1.,bad*factor))
    if key in ('231F','231J','232L') and profitable and base[1]>1. and granted[1]>1.:
        strong=max(0.,min(1.,min(energy[0,1],energy[1,1])))
        cap=min(1.25+.20*room,base[1])
        out[1]+=min(.025*factor,strong*factor*max(0.,cap-out[1]),max(0.,cap-out[1]))
    assert np.all(out>=1.-1.e-9) and np.all(out<=np.maximum(granted,base)+1.e-8)
    return out
def sim(*args,**kwargs):
    if kwargs.get('strength',1.)<=1.:return originalSim(*args,**kwargs)
    with patch.object(m0,'pace',capped):return originalSim(*args,**kwargs)
focus=variants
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
            if sig not in seen:
                seen[sig]=k+'-'+tag
                for c in costs:runs.append((k,tag,c,cfg,prior))
            cfg['source']=seen[sig];cfg['archive']=prior
    return mapping,folds,runs
def worker(item):
    k,tag,c,cfg,prior=item;factor=cfg['factor']
    frozen=fp(failedTest,c,cfg['source'])
    if frozen.is_file() and factor<=1.:
        import shutil
        x=load(frozen);assert x['nav'].shape==(N+1,) and np.isfinite(x['nav']).all()
        assert read(failedTest/'protocol.json')['parameters']['detail']['decisions'][k][tag]==json.loads(json.dumps(cfg))
        shutil.copyfile(frozen,fp(testsC,c,cfg['source']))
        return
    if prior:raise ValueError(prior)
    else:
        seq=[k]*(N+1)
        for i,r in cfg['off']:seq[i:r]=[B]*(r-i)
        seq[-1]=seq[-2]
        if all(v==B for v in seq):x=normal(c,B,'raw')
        else:x,_=sim(c,k,minute=False,route=seq,strength=factor)
        if factor==1.:
            last=next((i for i in range(cut,N)if seq[i]!=seq[cut]),N)
            ref=normal(c,seq[cut],'raw')['nav']
            np.testing.assert_allclose(x['nav'][:last+1],ref[:last+1],atol=1.e-9,rtol=1.e-10)
    z.store(fp(testsC,c,cfg['source']),**{f:x[f] for f in ('nav','cal','turn','rows','goal')})
    print(k,tag,c,'archive'if prior else 'ok',flush=True)
def run():
    if sealed(testsC):return
    assert sealed(fitC)
    mapping,folds,jobs=paths()
    freeze(testsC,[planC,fitC],dict(previous=digest(failedTest/'failed_run.json'),retry='1.2倍扰动时，收缩额不能超过原增强部分，保留原基础1.0下界。边界校正仅作用于三项扰动，原版和其余检验原样重放。DSR另记一次中断。',decisions=mapping,walk=folds,scope='原倍率撤去对正式最有利的执行区段，按主压分别选段再在两成本重放，另做0.8与1.2强度扰动。滚动504期和扩展均隔21期，每126期各候选和正式独立二选一，比较训练段较低双成本Calmar，平局正式优先。原时序持仓和调拨不断档。全部保留原BTC轮换，扰动增强限制、盈利延续、回收上限，不调换仓资格。'))
    try:
        csvout(testsC,'walk',folds)
        with ProcessPoolExecutor(int(os.getenv('MUF_N','4')))as pool:list(pool.map(worker,jobs))
        rows=[]
        for k in focus:
            for tag,v in mapping[k].items():
                for c in costs:
                    x=load(fp(testsC,c,v['source']));b=normal(c,B,'raw')
                    for ph in ['actual','late','post','dual','native94']:
                        l,r=phases[ph]
                        rows.append(dict(key=k,cost=c,case=tag,phase=ph,source=v['source'],**a.metric(x,b,l,r)))
        csvout(testsC,'checks',rows);end(testsC,paths=len(jobs))
    except Exception:fail(testsC);raise
if __name__=='__main__':run()
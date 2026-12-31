"""Locked robustness tests. Episodes change the daily instruction, never accrued inventory."""
from .z8_mti_fit_r1 import *
def parentkey(k):return '134C' if k.endswith('B')else '129E'
def variants_i():
    q=models[lead()]
    return {'143L':replace(q,amplitude=.75),'143H':replace(q,amplitude=1.25)}
def cuts_i(c):
    k=lead();x=regular(c,k);y=full(c,parentkey(k))
    changes=np.diff(np.log(x['nav']/y['nav']))
    sets={}
    for group,parts in [('event',breaks),('fixed',[(i,min(i+63,N))for i in range(cut,N,63)])]:
        positive=sorted([(i,j)for i,j in parts if i>=cut and changes[i:j].sum()>1.e-10],key=lambda q:-changes[slice(*q)].sum())
        for n in [1,3]:
            if len(positive)>=n:sets[c+group+str(n)]=sorted(positive[:n])
    return sets
def workers(c):
    k=lead();q=models[k]
    for name,variant in variants_i().items():
        v,log,m=simulate(c,name,variant,minute=True)
        persist(alt,c,name,'normal',v,log,m)
    cache={};rows=[];x=regular(c,k);parent0=parentkey(k)
    for case,parts in (cuts_i('main')|cuts_i('stress')).items():
        code=tuple(parts)
        if code not in cache:
            seq=[q]*1300
            for i,j in parts:seq[i-cut:j-cut]=[base_model(parent0)]*(j-i)
            v=simulate(c,k,q,route=seq)[0]
            np.testing.assert_allclose(v['nav'][:parts[0][0]+1],x['nav'][:parts[0][0]+1],rtol=1.e-10)
            storepath(alt,c+'-'+case,v);cache[code]=case,v
        label,v=cache[code]
        for b in [parent0,'124E','E']:
            y=full(c,b);m0=metric(v,y,0,N)
            rows.append(dict(key=k,cost=c,case=case,file=label,ref=b,grouping='parent',start=dates[parts[0][0]],delta=v['nav'][-1]/x['nav'][-1]-1,**m0))
    if rows:save(alt,'restore-'+c,rows)
    print(c,'restored',flush=True)
def folds(mode):
    seq=[base_model('129E')]*1300;records=[]
    for j in range(525,N,126):
        b=j-525 if mode=='roll'else 0;end=min(N,j+126)
        def score(k):return min(metric(regular(c,k),full(c,'E'),b,j-21)['calmar']for c in costs)
        candidates=['129E','134C',*choices]
        values={t:score(t)for t in candidates};k=max(candidates,key=values.get)
        p=models[k]if k in choices else base_model(k)
        seq[j-cut:end-cut]=[p]*(end-j)
        records.append(dict(trainStart=dates[b],trainEnd=dates[j-21],start=dates[j],end=dates[end],key=k,lower=values[k],n=end-j))
    return seq,records
def walk(c):
    k=lead();q=models[k];cache={};rows=[]
    for mode in ['expand','roll']:
        seq,records=folds(mode);key=tuple(seq)
        if key not in cache:
            x=simulate(c,k,q,route=seq)[0]
            np.testing.assert_allclose(x['nav'][:526],full(c,'129E')['nav'][:526],rtol=1.e-10)
            cache[key]=x
        x=cache[key];storepath(roll,c+'-'+mode,x)
        for b in ('129E','134C','124E','E'):
            y=full(c,b)
            for tag,l,r in [('joint',525,N),('late',train,N),('post',1091,N)]:
                rows.append(dict(cost=c,method=mode,ref=b,phase=tag,otherCM=metric(y,y,l,r)['calmar'],**metric(x,y,l,r)))
    save(roll,'walk-'+c,rows)
def run():
    assert check(fitdir)
    for p,fn in [(alt,workers),(roll,walk)]:
        if check(p):continue
        if p==alt:detail=dict(selected=lead(),variants={k:asdict(t)for k,t in variants_i().items()},masks=cuts_i('main')|cuts_i('stress'),comment='原倍率相对直接母版切回。主压各选后交叉回放，稀疏不足三段则标缺。')
        else:detail=dict(selected=lead(),schedules={k:folds(k)[1]for k in ['expand','roll']},comment='按原倍率历史低 Calmar 联合选择。保留开仓与跨期库存。配平用过整段训练数据，不用于早期折。')
        freeze(p,p.name,[plan,rawdir,fitdir],detail)
        try:
            for c in costs:fn(c)
            finish(p,selected=lead())
        except Exception as err:failed(p,err);raise
if __name__=='__main__':run()

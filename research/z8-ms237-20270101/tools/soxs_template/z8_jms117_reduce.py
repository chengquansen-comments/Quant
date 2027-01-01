"""Ten preregistered independent simplifications of the development leader."""
from .z8_jms117_run import *
from . import z8_jms117_run as search
# Keep diagnostic tracebacks available to the frozen measurement worker on Windows spawn.
import traceback
def measurement(job):
    with patch.object(search,'traceback',traceback,create=True):
        return search.measure(job)
family=a.a.m.d.locally(search.family,measure=measurement)
@lru_cache(1)
def leader():return read(P/'results.json')['results']['winner']
def config(k):
    parent=leader()if k in simple else k
    return *fixed[parent],simple.get(k,())
def intent(c,k):
    if k in (B,*fixed,*diag):return bank(c)[k]
    if k in simple:return bank(c,E)[k]
    i,j,g=config(k[:-1]);return target(c,i,j,g,.8 if k.endswith('L')else 1.2)[0]
@lru_cache(1)
def fitinfo():return {(r['cost'],r['key']):r for p in (P,E)if (p/'fit.csv').exists()for r in table(p,'fit')}
def resolve(c,k):
    ref=fitinfo()[c,k]['alias']
    return (P if ref in fixed or ref in diag else E),ref
def retrieve(c,k):
    if k in (B,J):return refpath(c,k),host(c)
    p,code=resolve(c,k)
    return load(pf(p,c,code)),host(c)
def riskpair(c,k):
    p,code=resolve(c,k);u=fitinfo()[c,k];x,b=retrieve(c,k)
    if float(u['scale'])!=1.:x=load(pf(p,c,code+'-fit'))
    if float(u['base'])!=1.:b=load(pf(p,c,code+'-fit'))
    assert abs(abs(a.vol(x)/a.vol(b)-1)-float(u['err']))<1.e-8
    return x,b
def lock():
    if (L/'results.json').exists():return check(L)
    check(P)
    writestage(L,'primary',[I,P],dict(winner=leader(),protection='实际承载压力检查不作删减，审批和持有资格独立。',reason='仅按922期排序，首选单项保留，所有简化从同一原型起步。',source=digest(Path(search.__file__))),__file__)
    ranking=[];d={(r['cost'],r['key']):r for r in table(P,'fit')}
    assert len(d)==214
    for n,k in enumerate(sorted(fixed,key=lambda q:rank(d,q),reverse=True)):
        assert n or k==leader()
        val=rank(d,k);ranking.append(dict(rank=n+1,key=k,matched=val[0],low=val[1],worst=val[2],prior=val[3],turn=-val[4]))
    csvout(L,'ranking',ranking)
    done(L,winner=leader())
def run():
    if (E/'results.json').exists():return check(E)
    lock()
    w=leader();i,j=fixed[w]
    writestage(E,'reduce',[L,D,I],dict(winner=w,method='十次删减独立。硬保护不删，移除因素后重算剩余因子权重。原型和简版各自对正式版做独立等风险，原档和配平版分别与原型比较。开发期原及配平主压各保留99.5%Calmar，年化不低超过0.5点，回撤不深超过0.1点。按删项数、低换手、低Calmar选。未过只取最接近的不同简版反证。',script=digest(Path(search.__file__))),__file__)
    checks0=[];fp={}
    for c in costs:
        w0,g,ds=context(c)
        inputs0={}
        for k in simple:
            amount=target(c,i,j,simple[k])[0]
            inputs0[k]=amount
            r=panel(c);ix=[2,0,1]
            pm=rules.generate((r[0],r[1][:,ix],r[2][:,ix]),w0[:,[0,3,1,2]],g,i,j,simple[k])[0]
            np.testing.assert_allclose(amount[:,[0,3,1,2]],pm,rtol=0,atol=1.e-10)
            checks0.append(dict(key=k,cost=c,different=sum(np.max(abs(amount-bank(c)[w]),1)>1e-10),removed=','.join(sorted(simple[k]))))
        z.store(E/f'{c}.npz',**inputs0)
        for key,arr in (bank(c)|inputs0).items():fp[c,key]=hashlib.sha256(arr.tobytes()).hexdigest()
    seen={};same={}
    for k in [*fixed,*simple]:same[k]=seen.setdefault(tuple(fp[c,k]for c in costs),k)
    csvout(E,'inputs',checks0);save(E,'aliases.json',same)
    sig=family(E,list(simple),same)
    full={(r['cost'],r['key']):r for r in table(P,'fit')}
    choices=[]
    for k in simple:
        good=True;ratios=[];turn=[]
        for c in costs:
            new=sig[c,k];base=full[c,w]
            good&=bool(int(new['matched']))and bool(int(base['matched']))
            for m0 in ['raw','']:
                change=lambda field:float(new[m0+field])-float(base[m0+field])
                rr=float(new[m0+'cm'])/float(base[m0+'cm'])
                good&=rr>=.995 and change('cagr')>=-.005 and change('dd')<=.001
                ratios.append(rr);turn.append(float(new[m0+'turn']))
        choices.append(dict(key=k,alias=same[k],dropped=len(simple[k]),pass0=int(good),minimum=min(ratios),turn=max(turn),changes=min(q['different']for q in checks0 if q['key']==k),equal=int(same[k]==w)))
    valid=[r for r in choices if r['pass0'] and r['changes']>0]
    if valid:pick=max(valid,key=lambda r:(r['dropped'],-r['turn'],r['minimum']))
    else:pick=max([r for r in choices if r['changes']>0],key=lambda r:r['minimum'])
    csvout(E,'decisions',choices)
    done(E,winner=w,representative=pick['key'],equivalent=[r['key']for r in choices if not r['changes']],pass0=bool(valid))
    print('locked',w,pick,flush=True)
if __name__=='__main__':
    try:run()
    except Exception:fail(L if not(L/'results.json').exists()else E);raise
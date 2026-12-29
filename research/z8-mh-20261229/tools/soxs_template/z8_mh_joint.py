"""Final interaction grid. No additional special dates, assets, or exceptions."""
from .z8_mh_speed import *
from . import z8_mh_speed as speed
J=H/'06-joint'
cross={}
for i,(tag,opt)in enumerate([('half',dict(pooling=.5)),('tiltHalf',dict(pooling=.5,n=10)),
        ('gearHalf',dict(pooling=.5,gear=True)),('tiltFull',dict(pooling=1.,n=10))]):
    for h,profile in enumerate(['39','35','40']):
        cross[str(47+3*i+h)]=(tag,opt,profile)
allcross={p+'-'+q:(p,*par) for p in parents for q,par in cross.items()}
allnames=versions|{k:'Z8.MH'+k[-2:]+'-MX'+k[:2]+'@0.1.0'for k in allcross}
allkeys=cohort+list(allcross)
def near(k):
    n=k[-2:]
    if n in cross:
        row,col=divmod(int(n)-47,3)
        other=row^1
        seq=[str(47+3*row+i) for i in range(3)if i!=col]+[str(47+3*other+col)]
    elif n in groups:
        seq=[code for code,(_,credit,kind)in groups.items()if code!=n and (credit,kind)==groups[n][1:]]
        if len(seq)<2:seq=['35','41']
    else:seq=(alternatives|peers)[n]
    return [k[:2]+'-'+q for q in seq]
def config0(k):
    if k in arms:return mods[arms[k][1]]
    if k in allcross:return allcross[k][2]
    return {}
@lru_cache(2)
def library(c):return eng.load(J/(c+'.npz'))
def security(c,k):
    if k in arms:return np.zeros(1301),prepared(c)['v_'+arms[k][-1]]
    if k in additions:return ribbon(c,k[-2:])
    return velocity(c,allcross[k][-1]if k in allcross else k[-2:])
def request(c,k):
    if k in arms:return prepared(c)[arms[k][1]]
    if k in allcross:return library(c)[allcross[k][1]]
    return prepared(c)['old']
def runleg(c,k,s='normal',scale=None,mask=(),wide=False,override=None,dynamic=None):
    if k not in allcross and dynamic is None:return simulate(c,k,s,scale,mask,wide,override)
    eng.boot()
    if s=='native':eng.native()
    p=k[:2];leg=eng.leg(c,'live');th=[z.spec[p][2]]*1301
    normal=eng.inp(c)['clip'];w=request(c,k).copy()if override is None else override.copy()
    signal,brake=[r.copy()for r in security(c,k)]
    if dynamic is not None:
        for i,key in enumerate(dynamic):
            assert key[:2]==p
            w[i]=request(c,key)[i]
            a0,b0=security(c,key);signal[i]=a0[i];brake[i]=b0[i]
        w[-1]=request(c,dynamic[-1])[-1]
    for l,h in mask:
        lo=max(0,l-CUT);hi=h-CUT
        if hi>lo:
            w[lo:hi]=normal[lo:hi];signal[lo:hi]=0.;brake[lo:hi]=0.
    fn=bindcredit(signal,brake)
    ref=None
    if not wide and s!='native':
        if dynamic is None and not mask and scale is None and s=='normal':
            ref=cache0(c,p,allcross[k][-1])
        else:ref=fn(c,s,scale,eng.inp(c)['base'],leg,th,['base']*1301,None)
    return fn(c,s,scale,w,leg,th,['wide'if wide else'clip']*1301,ref)
@lru_cache(6)
def cache0(c,p,label):
    return bindcredit(*velocity(c,label))(c,'normal',None,eng.inp(c)['base'],eng.leg(c,'live'),[z.spec[p][2]]*1301,['base']*1301,None)
@lru_cache(60)
def hist(c,k):
    if k not in allcross:return history(c,k)
    return eng.load(J/f'joint-{c}-{k}.npz')
def raw(c,k):
    if k not in allcross:return archive(c,k)
    return eng.load(J/f'{c}-{k}.npz')
def qualify(k):
    return all(m.d.locally(pass0,get=hist)(c,hist(c,k),k[:2]) for c in COST)
def lower(k,ph='post'):
    return min(stats(hist(c,k),*spans[ph])['calmar']for c in COST)
def worker(c):
    for k in allcross:
        x=runleg(c,k);y=joined(c,k[:2],x)
        t=k[:2]+'-'+allcross[k][-1]
        np.testing.assert_allclose(hist(c,t)['nav'][:LAUNCH+1],y['nav'][:LAUNCH+1],rtol=1.e-11)
        store(J/f'{c}-{k}.npz',**x)
        store(J/f'joint-{c}-{k}.npz',**y)
        print(c,k,flush=True)
def finalgrid():
    check(V)
    lock(J,'cross',dict(followup='观察前3轮后，最后检验2个方向是否可以叠加。半导体只用上涨半波动高于长期常态时的连续减速保护，不加回仓龄折扣。用10/20/30分别和加密可用额度、上行波动倾斜及相对档对照，保留分步。只做归因，不以单一阈值设立冠军。',grid=allcross,
         gates=protocol,center='07-48',neighbor={k:near(k)for k in allkeys},comparison='两母版各列原始最高和符合联合约束者，未达标不追认。若没有符合者，另验逐项最接近的研究观察。'),[V,P,I,B],allnames)
    signals={c:{}for c in COST};rows=[]
    for name,opt,_ in cross.values():
        if name in signals['main']:continue
        out=calculate(opt);error=validate(opt,False,out)
        for c in COST:
            w=j.t.make(c,{d:(v,)for d,v in out.items()},982)
            if name=='half':np.testing.assert_array_equal(w,prepared(c)['half'])
            signals[c][name]=w
            diff=abs(w[:-1]-prepared(c)['old'][:-1]).max(1)>1.e-10
            rows.append(dict(cost=c,method=name,n=diff.sum(),runs=runs(diff),perm=error))
    for c in COST:store(J/(c+'.npz'),**signals[c])
    tab(J/'support.csv',rows)
    with ProcessPoolExecutor(2)as pool:list(pool.map(worker,COST))
    seal(J,paths=2*len(allcross))
if __name__=='__main__':
    try:finalgrid()
    except Exception as e:fail(J,e);raise

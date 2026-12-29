"""Second registered mechanism: let existing V7 risk age more slowly only on a rising path."""
from .z8_mh_engine import *
from . import z8_mh_engine as core
B=H/'04-renew'
def parameters():
    return {
      '18':('agreement',10,.5,'none'),'19':('agreement',10,1.,'none'),
      '20':('efficiency',20,.5,'none'),'21':('efficiency',20,1.,'none'),
      '22':('agreement',10,1.,'turn'),'23':('agreement',10,.5,'turn'),
      '24':('efficiency',20,1.,'turn'),'25':('efficiency',20,.5,'turn'),
      '26':('agreement',5,1.,'turn'),'27':('agreement',15,1.,'turn'),
      '28':('agreement',5,1.,'none'),'29':('agreement',15,1.,'none'),
      '30':('efficiency',10,1.,'turn'),'31':('efficiency',30,1.,'turn'),
      '32':('efficiency',10,1.,'none'),'33':('efficiency',30,1.,'none')}
config=parameters()
additions={p+'-'+q:(p,*config[q])for p in parents for q in config}
allarms=[*arms,*additions]
names=ids|{k:'Z8.MH'+k[-2:]+'-MX'+k[:2]+'@0.1.0' for k in additions}
peers={'18':['19','28','29'],'19':['18','28','29'],'20':['21','32','33'],'21':['20','32','33'],
       '22':['23','26','27'],'23':['22','26','27'],'24':['25','30','31'],'25':['24','30','31']}
for first,pair in [('22',['26','27']),('19',['28','29']),('24',['30','31']),('21',['32','33'])]:
    for k in pair:peers[k]=[first,*[v for v in pair if k!=v]]
@lru_cache(36)
def ribbon(c,label):
    mode,n,cap,brake=config[label]
    nav=market(c)['x'][:,0]
    vals=np.diff(np.log(nav));signal=np.zeros(len(nav))
    for i in range(max(20,n),len(nav)):
        w=vals[i-n:i]
        if mode=='agreement':
            signal[i]=float(sum(w)>0 and sum(vals[i-20:i])>0)
        else:signal[i]=max(0.,sum(w)/max(1.e-12,sum(abs(w))))
    return signal*cap,prepared(c)['v_'+brake]
def bindcredit(signal,brake):
    src=inspect.getsource(eng.engine)
    label="            return super().apply(i,raw,share,r,common,fv)"
    fragment="""            ix=max(0,i+(1206 if self.native else 0)-int(s=='single'))
            active=float(credit[ix])
            prior=getattr(self,'renewed',0.)
            requested=max(0.,1.-fv)*active
            self.renewed=min(requested,prior+.0625)
            # No credit beyond the original age deduction. Respect the stricter cooldown cap.
            q=min(1.,fv+self.renewed,1.-cool[ix])
            self.renewed=max(0.,q-fv)
            if fv>0:common[4:]*=q/fv
            assert 0<=q<=1. and q<=1.-cool[ix]+1.e-10
            fv=q
"""
    assert src.count(label)==1
    ns=dict(vars(eng),credit=signal,cool=brake)
    exec(compile(src.replace(label,fragment+label),'<aged V7 persistence>','exec'),ns)
    return ns['engine']
def execute(c,key,s='normal',scale=None,mask=(),wide=False,early=None,dynamic=None):
    if key in arms:return replay(c,key,s,scale,mask,early,wide,dynamic)
    p=key[:2];label=key[-2:]
    eng.boot()
    if s=='native':eng.native()
    signal,brake=[x.copy()for x in ribbon(c,label)]
    if dynamic:
        signal.fill(0.);brake.fill(0.)
        for i,k in enumerate(dynamic):
            if k in additions:
                t,r=ribbon(c,k[-2:]);signal[i]=t[i];brake[i]=r[i]
    for l,h in mask:
        t=max(0,l-CUT);signal[t:h-CUT]=0.;brake[t:h-CUT]=0.
    fn=bindcredit(signal,brake)
    th=[z.spec[p][2]]*1301
    leg=eng.leg(c,'live')
    x=eng.inp(c)
    ref=None
    if not wide and s!='native':
        ref=fn(c,s,scale,x['base'],leg,th,['base']*1301,None)
    return fn(c,s,scale,early if wide else x['clip'],leg,th,['wide' if wide else 'clip']*1301,ref)
@lru_cache(90)
def get(c,key):
    if key in additions:return eng.load(B/f'joint-{c}-{key}.npz')
    return trial(c,key)
def stats(x,l,h):return z.metric(x,l,h)
def pass0(c,x,p):
    for phase in ['full','pre','post']:
        l,h=spans[phase];st=stats(x,l,h);base=stats(get(c,p),l,h)
        if st['calmar']<base['calmar']-1.e-9:return False
        if phase=='post':
            if st['dd']>base['dd']+1.e-10:return False
            for b in (p,'R','B'):
                par=stats(get(c,b),l,h)
                if st['multiple']<=par['multiple']or st['calmar']<=par['calmar']:return False
    return True
def postscore(k):return min(stats(get(c,k),LAUNCH,N)['calmar']for c in COST)
def thresholds():
    out=[]
    for c in COST:
        for n in [5,10,15,20,30]:
            for l,h in ((0,982),(982,1300)):
                nav=market(c)['x'][:,0]
                mv=np.array([nav[i]/nav[i-n]-1 for i in range(max(n,l),h)])
                active=mv>0
                out.append(dict(cost=c,n=n,start=l,up=int(active.sum()),other=int((~active).sum()),pos=runs(active),neg=runs(~active)))
    return out
def work2(c):
    eng.boot()
    for k in additions:
        p=k[:2]
        x=execute(c,k)
        y=joined(c,p,x)
        store(B/f'{c}-{k}.npz',**x)
        store(B/f'joint-{c}-{k}.npz',**y)
        print(c,k,time.strftime('%H:%M:%S'),flush=True)
def run2():
    check(P)
    support=thresholds()
    lock(B,'carry',dict(parent=protocol,config=config,support=support,ids=additions,neighbors=peers,
      trial='看到第一轮减速保护只能改善回撤，新增独立机制。用原V7已完结净值的10和20期方向共同向上，或20期净涨幅除总绝对波动的正部。逐期最多恢复6.25个点，最多原仓龄所扣部分的半数或全部，不改未扣目标，不回收同日释放，不绕过95%压力线。单独与减速保护联合。5/15、10/30仅作邻域。资格及反证沿用第一轮。后验研究，不追认前瞻。'),[P,I],names)
    tab(B/'thresholds.csv',support)
    with ProcessPoolExecutor(2)as pool:list(pool.map(work2,COST))
    seal(B,n=2*len(additions))
if __name__=='__main__':
    try:run2()
    except Exception as e:fail(B,e);raise

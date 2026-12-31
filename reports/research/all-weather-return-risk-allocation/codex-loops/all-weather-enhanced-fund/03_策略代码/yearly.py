"""按过去五个完整年度的双成本表现挑选当年的配置规则。"""
from pathlib import Path
import numpy as np,pandas as pd
import portfolio as a
root=Path(__file__).resolve().parent
spec=pd.read_csv(root/'data/structures.csv').set_index('key')
sy=a.names
bound=.0125856
ddcap=.1524
stock_pair=[0,5]
def es(arr):
    m=int(np.ceil(len(arr)*.05))
    return -np.partition(arr,m-1)[:m].mean()
def fit(c):
    if c(1.):return 1.
    if not c(0.):return 0.
    l,h=0.,1.
    for _ in range(40):
        z=(l+h)*.5
        if c(z):l=z
        else:h=z
    return l
def stock(q,delta):
    x=q.copy();x[[0,5]]+=delta;x[6]-=delta.sum();return x
def make(i,s,v,ret):
    # 只接受当期原始目标与截至该收盘的 210 天。
    q=v['FIRST'].copy();L=q[9];raw=q[7];q=q[:7]
    full=v['FULL'][:7]
    C=a.st.covariance(ret,.25)
    ok=lambda w:a.rc(w,C)<=L+2.e-10
    downside=np.argsort(ret[:,0])[:21]
    d=np.eye(7)[[1,2]]-np.eye(7)[6]
    b0=q[1:3].copy()
    B=d@C@d.T
    bvar=b0@B@b0
    stress=(ret[downside]@d.T).mean(0)
    anchor=stress@b0
    release=0.;extra=0.;rejected=0
    if s.fund!='raw':
        I=b0[1]*(1.-.01*float(s.fund[1:]))
        Z=B[0,1]*I
        T=(np.sqrt(Z*Z+B[0,0]*(bvar-B[1,1]*I*I))-Z)/B[0,0]
        cash=b0.sum()-I-T
        if cash>0. and (s.fund[0]!='H' or (stress.min()>0 and stress@[T,I]>=anchor)):
            release=cash;extra=T-b0[0]
            q[1:3]=T,I;q[6]+=cash
            assert abs(q[1:3]@B@q[1:3]-bvar)<1.e-12
        else:rejected=1
    spare=max(0.,q[6]-(raw-q[4]))
    to_gold=min(.30-q[3],spare*.5 if s.route=='pair' else release if s.route=='gold' else 0.)
    q[3]+=to_gold;q[6]-=to_gold
    cur=q[[0,5]];costs=np.maximum(0,-(ret[np.argsort(ret@full)[:11]][:,[0,5]]-ret[np.argsort(ret@full)[:11]][:,[6]]).mean(0))
    split={'spy':0.,'qqq':1.,'half':.5,'tail':costs[0]/costs.sum() if costs.sum()>0 else .5,'origin':cur[1]/cur.sum(),'c75':.75,'c100':1.}[s.structure]
    mix=np.array([1.-split,split])
    if s.structure.startswith('c'):q=stock(q,cur.sum()*mix-cur)
    if not ok(q):
        base=stock(q,-q[[0,5]])
        assert ok(base)
        q=base+fit(lambda x:ok(base+(q-base)*x))*(q-base)
    else:
        room=min(.65-cur.sum(),spare-to_gold)
        if s.route in ['none','gold']:room=min(room,full[0]+full[5]-cur.sum())
        trial=stock(q,mix*max(0.,room))
        q=q+fit(lambda x:ok(q+(trial-q)*x))*(trial-q)
    prior=v['FIRST'][:7];peak=es(ret@q);default=es(ret@prior);alpha=1.
    if s.guard=='yes' and peak>bound:
        alpha=fit(lambda u:es(ret@(prior+u*(q-prior)))<=bound)
        q=prior+alpha*(q-prior)
        if not ok(q):q=prior.copy();alpha=0.
    assert q.min()>=-1e-9 and abs(q.sum()-1)<1.e-8 and q[6]>=raw-q[4]-1e-9 and ok(q)
    assert q[0]+q[5]<=.65+1.e-9 and q[1:3].sum()<=.65+1.e-9 and q[3]<=.300000001 and raw<=.300000001
    rec=dict(bond_release=release,TLT_increase=extra,compression_rejected=rejected,GLD_increase=to_gold,proposed_QQQ_share=split,
        first_es=default,proposed_es=peak,fill_fraction=alpha,final_es=es(ret@q),bond_sd_before=np.sqrt(bvar*252),
        bond_sd_after=np.sqrt(q[1:3]@B@q[1:3]*252),hedge_before=anchor,hedge_after=stress@q[1:3])
    return np.r_[q,raw,a.rc(q,C),L],rec
rc=a.rc
def addable(x,delta,C,cap):
    # 在自筹资金的射线上，股票 Euler 约束为二次式；二分核对命中点。
    if rc(x,C)>cap+2e-10:return 0.
    if rc(x+delta,C)<=cap+2e-10:return 1.
    L=0.;U=1.
    for _ in range(37):
        m=(L+U)/2
        if rc(x+delta*m,C)<=cap+2e-10:L=m
        else:U=m
    return L
def budget(w,raw,keep):
    return max(0.,w[6]-max(0.,raw-w[4])-keep)
def add_stock(w,split,t,L,room,rate):
    limit=max(0.,min(room,.65-w[0]-w[5]))
    delta=np.zeros(7);delta[stock_pair]=split*limit;delta[6]=-limit
    avail=limit*addable(w,delta,vol[t],L) if limit>1.e-10 else 0.
    return avail,split*(avail*rate)
def walk(target,r,out0):
    sel={};checks=[];choices=[]
    for y in sorted(set(a.yearmap)):
        pick='FIRST';top=0.
        if y>=2014:
            mask=(a.yr>=y-5)&(a.yr<y)
            for k in ['V-PAIR','H-PAIR','ADD-TAIL','PAIR','JOINT','GUARD','JOINT-G','HEDGE-G']:
                vals=[];ok=True
                obs=dict(year=y,key=k,start=a.dates[mask][0],end=a.dates[mask][-1])
                for mode in ('regular','high'):
                    stats=a.risk(r[k,mode],mask)
                    ok &= stats['max_drawdown']<=ddcap and stats['daily_es95']<=bound
                    vals.append(stats['cagr']-a.risk(r['FIRST',mode],mask)['cagr'])
                    obs.update({mode+'_'+v:stats[v] for v in ['cagr','max_drawdown','daily_es95']})
                checks.append(dict(**obs,ok=ok,score=min(vals)))
                if ok and min(vals)>top:top=min(vals);pick=k
        choices.append(dict(year=y,selected=pick,score=top));sel[y]=pick
    out0('selection',choices);out0('training',checks)
    return np.stack([target[sel[yr]][i] for i,yr in enumerate(a.yearmap)])

def build(save):
    global vol
    vol={t:a.st.covariance(a.ret[t-209:t+1],.25)*252 for t in a.marks}
    first=a.build_targets('FIRST')[:,:10]
    first[:,9]=a.limit
    targets={'FIRST':first}
    rr={}
    for i,t in enumerate(a.marks):
        q=first[i];w=q[:7].copy();raw=q[7];L=a.limit[i]
        spl=w[stock_pair]/w[stock_pair].sum()
        _,extra=add_stock(w,spl,t,L,budget(w,raw,0),1.)
        w[stock_pair]+=extra;w[6]-=extra.sum()
        for k,row in spec.iterrows():
            v,_=make(i,row,{'FIRST':q,'FULL':w},a.ret[t-209:t+1])
            targets.setdefault(k,[]).append(v)
    for k,table in targets.items():
        for m in ('regular','high'):
            rows,_,_=a.replay(table,m,{})
            rr[k,m]=a.changes(rows)
    return walk(targets,rr,save)

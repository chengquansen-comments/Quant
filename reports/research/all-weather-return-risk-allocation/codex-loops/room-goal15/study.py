"""GT15: fixed ten-loop historical challenge. All decisions precede next-open execution."""
from pathlib import Path
import hashlib,json,argparse,sys
from datetime import date
import pandas as pd,numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'parent'))
import experiment as a
import five
SY=a.names
EQ=[0,5]
GROUPS=[EQ,[1,2],[3],[4]]
V=pd.read_csv(ROOT/'versions.csv').set_index('key')
KEYS=V.index.tolist()
ANCH=KEYS[:4]
COSTS=a.costs
BOUND=.0125856
def read(f):return pd.read_csv(f,float_precision='round_trip')
def years(d):return ((date.fromisoformat(d[-1])-date.fromisoformat(d[0])).days+1)/365.2425
def save(out,label,data):
    df=pd.DataFrame(data)
    df.to_csv(out/(label+'.csv'),index=False,encoding='utf-8-sig')
    return df
def gz(out,label,data):
    pd.DataFrame(data).to_csv(out/(label+'.csv.gz'),index=False,compression={'method':'gzip','mtime':0})
def build():
    global X,R,marks,N,days,years_i,original,W,T,covs,signaldate,shadow,phases,events,valid,market,bench
    for f,h in json.loads((ROOT/'freeze.json').read_text()).items():
        assert hashlib.sha256((ROOT/f).read_bytes()).hexdigest()==h,f
    a.build()
    X=a.cl;R=a.ret;marks=a.marks;N=len(marks);days=a.dates;years_i=a.yearmap
    signaldate=np.array(a.days)[marks]
    bench=read(ROOT/'anchor_returns.csv')
    assert np.array_equal(bench.date,days)
    tg=read(ROOT/'anchors.csv');original={}
    for k in ANCH:
        q=tg[tg.key==k]
        assert np.array_equal(q.signal,signaldate)
        original[k]=q[SY+['raw_DBC','stock_rc','limit']].values
    for k in ('ROOM','FIRST'):
        assert abs(original[k][:,:9]-a.build_targets(k)[:,:9]).max()<1.e-8
    covs=np.array([a.st.covariance(R[t-209:t+1],.25)*252 for t in marks])
    W=raw(original['WALK'])
    market=np.column_stack([np.sqrt(X[:,0]*X[:,5]),np.sqrt(X[:,1]*X[:,2]),X[:,3:5]])
    shadow=np.r_[1.,np.cumprod(1+bench.WALK_regular.values)]
    T=marks-a.start+1
    _,_,_,phases,events,gain=next(five.markets(X,a.start-1,len(days)))
    valid=gain>0
def raw(q):
    x=q[:,:6].copy();x[:,4]=q[:,7];return x
def protected(i,q):
    return a.st.protected(q,a.guard[marks[i]],.5)
def rc(i,w):
    return 0. if w[:6].sum()<1.e-12 else a.rc(w,covs[i])
def make(i,w):
    # Reject borrowing. Individual group overflow goes to bills.
    y=w.copy()
    assert y.min()>=-1.e-9 and y.sum()<=1.+1e-9
    y=np.maximum(y,0.)
    for g,c in zip(GROUPS,[.65,.65,.3,.3]):
        if y[g].sum()>c:y[g]*=c/y[g].sum()
    cap=a.limit[i]
    if rc(i,protected(i,y))>cap+1.e-10:
        l,h=0.,1.;s=y[EQ].copy()
        for _ in range(40):
            m=.5*(l+h)
            y[EQ]=s*m
            if rc(i,protected(i,y))<=cap+1.e-10:l=m
            else:h=m
        y[EQ]=s*l
    q=protected(i,y)
    assert rc(i,q)<=cap+2.e-9 and q[6]+q[4]>=y[4]-1.e-9
    return np.r_[q,y[4],rc(i,q),cap]
def pack(z):return np.stack([make(i,q) for i,q in enumerate(z)])
def norm(x):return x/x.sum() if x.sum()>0 else np.zeros_like(x)
def spans(v):
    b=np.array(v,dtype=int)
    return np.flatnonzero(np.diff(np.r_[0,b,0])).reshape(-1,2)
def eligible(t,n):
    # Closed dates only. An asset printed a rolling n-day high in the last 21 sessions.
    hi=np.any(np.stack([X[h,:6]>=X[h-n+1:h+1,:6].max(0) for h in range(t-20,t+1)]),axis=0)
    return hi&(X[t,:6]/X[t-63,:6]>X[t,6]/X[t-63,6])
def carry(k,diag):
    # Reconstruct actual inventory for the monthly sell decision, then cross-check against replay.
    scale={'L02':.5,'L02a':.25,'L02b':.75,'L02c':.5}[k]
    u=np.zeros(6);cash=nav=1.e5;held=np.zeros(6)
    prior=np.zeros(6,bool);pending=None;rawdbc=0.
    seq=[];navs=[]
    lookup={t:i for i,t in enumerate(marks)}
    for t in range(a.start-1,len(days)+a.start):
        if t>=a.start:
            cash*=a.op[t,6]/X[t-1,6]
            if pending is not None:
                u,cash,_,_=a.st.settle(u,cash,pending,a.op[t,:6],.001)
                pending=None
            cash*=X[t,6]/a.op[t,6]
            nav=cash+u@X[t,:6];navs.append(nav);held=u*X[t,:6]/nav
        if t in lookup:
            i=lookup[t];q=W[i].copy()
            hit=(eligible(t,126) if k!='L02c' else np.ones(6,bool)) & ~prior
            hit[4]=False
            add=(held-q).clip(min=0)*hit*scale
            buys=(q-held).clip(min=0);buys[4]=0
            free=max(0.,1-q.sum());available=free+buys.sum()
            if add.sum()>available:add=norm(add)*available
            fund=norm(buys)*max(0.,add.sum()-free)
            z=make(i,q+add-fund)
            prior=(z[:6]>q+1.e-9)&(add>0)
            seq.append(z);rawdbc=z[7];pending=z[:6]*nav/X[t,:6]
            diag.append(dict(key=k,signal=a.days[t],request=add.sum(),kept=np.minimum(add,(z[:6]-q).clip(min=0)).sum(),displaced=fund.sum(),active=int(prior.sum())))
        elif t<len(X)-1 and a.guard[t]!=a.guard[t-1] and rawdbc>0:
            pending=u.copy()
            w4=min(held[4],rawdbc*.5) if a.guard[t] else held[4]+max(0,min(rawdbc-held[4],.30-held[4],cash/nav))
            pending[4]=nav*w4/X[t,4]
    return np.stack(seq),np.array(navs)
def local(k,i,t,diag):
    x=W[i].copy()
    if k.startswith('L03'):
        n={'L03a':63,'L03b':189}.get(k,126)
        y=R[t-n+1:t+1];p=y[:,0]-y[:,6];q=y[:,5]-y[:,6]
        beta=np.cov(p,q)[0,1]/p.var(ddof=1)
        lead=(q-beta*p).sum()
        if k=='L03c':lead=np.log(X[t,5]/X[t-n,5])-np.log(X[t,0]/X[t-n,0])
        share=.75 if lead>0 or k=='L03d' else .25
        w=x[EQ];basevol=np.sqrt(w@covs[i][np.ix_(EQ,EQ)]@w)
        dest=np.array([1-share,share])
        newvol=np.sqrt(dest@covs[i][np.ix_(EQ,EQ)]@dest)
        x[EQ]=dest*min(w.sum(),basevol/newvol)
        diag.append(dict(key=k,signal=a.days[t],beta=beta,score=lead,share=share))
    elif k.startswith('L04'):
        n={'L04a':63,'L04b':189}.get(k,126)
        r=market[t-n+1:t+1]/market[t-n:t]-1
        hit=(r[:,:,None]>r[:,None,:]).mean(0).sum(1)/3
        abswin=(r>R[t-n+1:t+1,[6]]).mean(0)
        strength=market[t]/market[t-n]-X[t,6]/X[t-n,6]
        ok=(hit>.5)&(abswin>.5)
        if k=='L04c':ok=strength>0;hit=strength
        if a.guard[t] and k!='L04d':ok[3]=False
        winners=np.array([int(z)for z in np.argsort(-hit,kind='stable') if ok[z]][:2],int)
        return winners,hit,abswin
    elif k.startswith('L06'):
        n={'L06a':63,'L06b':189}.get(k,126)
        ex=X[t,:6]/X[t-n,:6]-X[t,6]/X[t-n,6]
        trend=ex>0
        if k!='L06d':trend &= X[t,:6]<X[t-21,:6]
        if k=='L06c':trend &= X[t,:6]>X[t-5,:6]
        if a.guard[t]:trend[4]=False
        score=ex/R[t-62:t+1,:6].std(0,ddof=1)
        best=[max([d for d in g if trend[d]],key=lambda d:score[d])for g in GROUPS if any(trend[g])]
        return np.array(sorted(best,key=lambda d:-score[d])[:2],int),score,trend
    return x
def breadth(k,diag):
    multi=k.startswith('L04')
    prev=set();out=[]
    for i,t in enumerate(marks):
        pick,score,flag=local(k,i,t,diag)
        w=W[i].copy()
        x=np.zeros(6)
        if multi:
            w*=.80
            if k=='L04d':
                for g in GROUPS:x[g]=.05/len(g)
            else:
                for b in pick:x[GROUPS[b]]=(.1 if b in prev else .05)/len(GROUPS[b])
        else:
            for b in pick:x[b]=.05 if b in prev else .025
            if x.sum()>1-w.sum():x=norm(x)*max(0.,1-w.sum())
        out.append(w+x);prev=set(pick)
        diag.append(dict(key=k,signal=a.days[t],chosen=' '.join(map(str,pick)),extra=x.sum(),scores=' '.join('%.6g'%v for v in score)))
    return pack(out)
def trend(k,diag):
    n={'L05a':84,'L05b':168}.get(k,126)
    fraction=1. if k=='L05d' else .50
    held=[None]*4;out=[]
    for i,t in enumerate(marks):
        w=np.zeros(6)
        for j,g in enumerate(GROUPS):
            old=held[j]
            if k=='L05c':old=None
            level=.5
            if old is not None and X[t,old]>X[t-n//2+1:t+1,old].min():
                level=1.
            else:
                entries=[b for b in g if X[t,b]>=X[t-n+1:t+1,b].max() and not (b==4 and a.guard[t])]
                old=max(entries,key=lambda b:X[t,b]/X[t-n:t,b].max()) if entries else None
            held[j]=old
            if old is not None:w[old]=level*[.40,.25,.20,.15][j]
        diag.append(dict(key=k,signal=a.days[t],chosen=' '.join(str(x) for x in held),active=w.sum()))
        out.append((1-fraction)*W[i]+fraction*w)
    return pack(out)

def pathrisk(source,cap=.05,bond=False):
    desired=[];ratio=[];risk=[]
    for i,t in enumerate(marks):
        hist=R[t-125:t+1]@source[i,:7]
        path=np.r_[1.,np.cumprod(1+hist)]
        worst=(1-path/np.maximum.accumulate(path)).max()
        scale=min(1.,cap/max(worst,1e-12))
        q=raw(source[i:i+1])[0]
        w=scale*q
        if bond:w[2]+=min((1-scale)*q.sum()*.5,max(0.,.65-w[1:3].sum()))
        ratio.append(scale);risk.append(worst);desired.append(w)
    return pack(desired),ratio,risk
def recovery(k):
    levels=[];state=0;floor=1.;peak=1.;wait=False
    fast,slow={'L08a':(1/3,2/3),'L08b':(2/3,5/6)}.get(k,(.5,.75))
    rows=[]
    for j,t in enumerate(T):
        high=shadow[:t+1].max();now=shadow[t];dd=1.-now/high
        prior=state;depth=0.
        if k=='L08c':
            choice=2 if dd>=.075 else 1 if dd>=.05 else 0
            state+=int(np.sign(choice-state))
        elif state==0:
            if dd<.05 or now<floor:wait=False
            if dd>=.05 and not wait:
                state=1;peak=high
                x=np.flatnonzero(shadow[:t+1]>=high-1.e-14)[-1]
                floor=shadow[x:t+1].min()
        else:
            new_low=shadow[T[j-1]+1:t+1].min()
            breached=new_low<floor
            floor=min(floor,new_low)
            depth=(now-floor)/max(peak-floor,1.e-12)
            if state==1 and dd>=.075 and (breached or depth<fast):state=2
            elif breached:pass  # 本月刷新低点时，该次收盘不恢复任何风险档位。
            elif state==2 and depth>=fast:state=1
            elif state==1 and depth>=slow:state=0;wait=dd>=.05
        levels.append(1.-.25*state)
        rows.append(dict(key=k,signal=signaldate[j],shadow_drawdown=dd,scale=levels[-1],prior=prior,current=state,observed=now,peak=peak,floor=floor,repaired=depth))
    return np.array(levels),rows
def choose(k,rr,goals,training,choices,pathdiag):
    growth=k.startswith('L09')
    look={'L10b':3,'L10c':7}.get(k,5)
    if growth:menu=['L%02d'%j for j in range(2,7)]
    elif k=='L10d':menu=['WALK']+['L%02d'%j for j in range(1,10)]
    else:menu=['WALK']+[name for name,r in V.iterrows()if 0<r['loop']<=8 and r.role!='posthoc']
    result=np.empty((N,6))
    for y in sorted(set(years_i)):
        ranked=[];mask=(a.yr>=y-look)&(a.yr<y)
        if y>=2009+look:
            for cand in menu:
                score=[];ok=True;vals={}
                for m in ['regular','high']:
                    v=a.risk(rr[cand,m],mask)
                    threshold=a.risk(rr['WALK',m],mask)['cagr'] if growth else 0
                    score.append(v['cagr']-threshold)
                    if not growth:ok &= v['max_drawdown']<=.10 and v['daily_es95']<=BOUND
                    vals.update({m+'_'+z:v[z] for z in ['cagr','max_drawdown','daily_es95']})
                if growth:ok &= min(score)>1.e-12
                training.append(dict(key=k,year=y,source=cand,begin=days[mask][0],end=days[mask][-1],score=min(score),admit=int(ok),**vals))
                if ok:ranked.append((min(score),cand))
        ranked.sort(key=lambda x:-x[0])
        selected=[s[1] for s in ranked[:2 if k=='L10a' else 1]]
        if not selected:selected=['WALK' if growth else 'L01']
        choices.append(dict(key=k,year=y,lookback=look,selected='+'.join(selected),admitted=len(ranked),fallback=int(len(ranked)==0)))
        result[years_i==y]=np.mean([raw(goals[c])[years_i==y] for c in selected],axis=0)
    if k=='L09':return pathrisk(pack(result))[0]
    if k=='L09b':result*=recovery('L08')[0][:,None]
    if k=='L09c':result*=.70
    return pack(result)
def solve(k,rr,goals,log,stages,choices):
    shadow_nav=None
    if k in ANCH:z=original[k]
    elif k.startswith('L01'):
        z=pack((raw(original['FIRST']) if k=='L01c' else W)*{'L01a':.6,'L01b':.8}.get(k,.7))
    elif k.startswith('L02'):z,shadow_nav=carry(k,log)
    elif k.startswith('L03'):z=pack([local(k,i,t,log) for i,t in enumerate(marks)])
    elif k.startswith('L04') or k.startswith('L06'):z=breadth(k,log)
    elif k.startswith('L05'):z=trend(k,log)
    elif k.startswith('L07'):
        z,scale,risk=pathrisk(original['WALK'],{'L07a':.04,'L07b':.06}.get(k,.05),k=='L07d')
        if k=='L07c':scale=np.full(N,np.mean(scale));z=pack(W*scale[:,None])
        log.extend(dict(key=k,signal=signaldate[i],scale=scale[i],risk=risk[i]) for i in range(N))
    elif k.startswith('L08'):
        w,h=recovery('L08' if k=='L08d' else k)
        if k=='L08d':w[:]=w.mean();h=[dict(key=k,signal=s,scale=w[0])for s in signaldate]
        log.extend(h);z=pack(W*w[:,None])
    else:z=choose(k,rr,goals,stages,choices,log)
    return z,shadow_nav
def review(l,rr,info):
    k='L%02d'%l
    h=next(o for o in info if o['key']==k and o['mode']=='regular' and o['window']=='full')
    v=rr[k,'regular'];ref=rr['WALK','regular']
    nav=np.r_[1.,(1+v).cumprod()]
    before=nav[events]
    dd=1-nav/np.maximum.accumulate(nav)
    q=dict(loop=l,key=k,wood5=np.mean((nav[events+5]/before-1)[valid]),wood21=np.mean((nav[events+21]/before-1)[valid]),
       false5=np.mean((nav[events+5]/before-1)[~valid]),up=v[ref>0].sum()/ref[ref>0].sum(),
       down=v[ref<0].sum()/ref[ref<0].sum(),ulcer_sessions=np.sqrt((dd**2).mean()),es=h['daily_es95'],
       over10=int(sum(dd[i:j].max()>.10 for i,j in spans(dd>1.e-10))),turnover=h['turnover'],bill=h['BIL'],cagr=h['cagr'],max_drawdown=h['max_drawdown'])
    return q
def run(out):
    out.mkdir(exist_ok=True,parents=True);build()
    rr={};ledger={};goals={};rows=[];tx=[];checks=[];tg=[];log=[];stages=[];choices=[];reviews=[]
    for k,entry in V.iterrows():
        loop=int(entry['loop']);target,shadow_nav=solve(k,rr,goals,log,stages,choices)
        goals[k]=target;normal={}
        for i,t in enumerate(marks):
            z=target[i];w=z[:7];var=w*(covs[i]@w)
            assert min(w)>=-1.e-10 and abs(w.sum()-1)<1.e-9 and w[6]+w[4]>=z[7]-1.e-9
            assert z[8]<=a.limit[i]+2.e-9 and max(w[0]+w[5],w[1]+w[2])<=.65+1.e-9
            tg.append(dict(key=k,signal=a.days[t],execution=a.days[t+1],**dict(zip(SY,w)),raw_DBC=z[7],stock_rc=z[8],limit=a.limit[i],vol=np.sqrt(var.sum()),**dict(zip(['rc_'+h for h in SY],var/var.sum()))))
        for m,bp in COSTS.items():
            tab,orders,err=a.replay(target,m,normal)
            v=a.changes(tab);rr[k,m]=v
            gap=abs(v-bench[k+'_'+m].values).max() if k in ANCH else None
            if k in ANCH:assert gap<1.e-10
            if m=='regular':
                if shadow_nav is not None:assert abs(shadow_nav-tab[:,0]).max()<1.e-6
                ledger[k]=tab
                tx.extend([[k]+j for j in orders])
            checks.append(dict(key=k,mode=m,anchor_error=gap,error=err,over_stock_cap_days=int(sum((tab[:,3]+tab[:,8])>.65+1e-9))))
            for h,mask in [('full',a.win['全期']),('since2014',a.win['2014起'])]:
                q=a.risk(v,mask)
                rows.append(dict(key=k,loop=loop,name=entry['name'],version=entry.version,role=entry.role,mode=m,bps=bp,window=h,**q,
                   **dict(zip(SY,tab[mask,3:10].mean(0))),stock=(tab[mask,3]+tab[mask,8]).mean(),turnover=tab[mask,1].sum()/years(days[mask]),fee=tab[mask,2].sum(),
                   beta=np.cov(v[mask],a.stocks_ret[mask])[0,1]/np.var(a.stocks_ret[mask],ddof=1),
                   target=q['cagr']>=.15 and q['max_drawdown']<=.10,tail_pass=q['daily_es95']<=BOUND))
        print(k, *['%.4f'%(rows[-10][f]*100) for f in ['cagr','max_drawdown','daily_es95']],flush=True)
        if loop and k==V[V['loop']==loop].index[-1]:
            q=review(loop,rr,rows);reviews.append(q)
            save(out,'checkpoints',reviews)
            save(out,'results',rows)
            print('review',loop,'wood/fire/soil/metal/water',*[round(q[i]*100,3)for i in ('wood5','up','ulcer_sessions','es','turnover')],flush=True)
    save(out,'checks',checks);save(out,'targets',tg);save(out,'signals',log);save(out,'training',stages);save(out,'selection',choices)
    save(out,'nav',pd.DataFrame({'date':days,**{k:v[:,0]for k,v in ledger.items()}}))
    gz(out,'orders',pd.DataFrame(tx,columns=['key','signal','execution','monthly','turnover_usd','fee']+SY))
    gz(out,'returns',pd.DataFrame({'date':days,**{k+'_'+m:v for (k,m),v in rr.items()}}))
    gz(out,'ledger',pd.concat([pd.DataFrame(z,columns=['nav','turnover','fee']+SY+['pnl_'+b for b in SY]).assign(date=days,key=k) for k,z in ledger.items()],ignore_index=True))
if __name__=='__main__':
    c=argparse.ArgumentParser();c.add_argument('--out',type=Path,default=ROOT/'replay')
    run(c.parse_args().out)


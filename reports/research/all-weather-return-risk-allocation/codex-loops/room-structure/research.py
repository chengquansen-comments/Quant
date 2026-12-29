"""结构研究。仅在归档七资产数据上运行。"""
from pathlib import Path
from datetime import date
import numpy as np, pandas as pd
import sys,json,hashlib,argparse
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'parent'))
import experiment as a
sy=a.names
spec=pd.read_csv(root/'versions.csv').set_index('key')
keys=list(spec.index)
anchors=keys[:4]
N=keys.index('FULL')
bound=.0125856
ddcap=.1524
def read(f):return pd.read_csv(root/f,float_precision='round_trip')
def yrs(d):return ((date.fromisoformat(d[-1])-date.fromisoformat(d[0])).days+1)/365.2425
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
def plan(out0):
    for f,h in json.loads((root/'freeze.json').read_text()).items():
        assert hashlib.sha256((root/f).read_bytes()).hexdigest()==h,f
    a.build()
    g=read('anchors.csv');maps={};audit=[]
    for k in anchors:
        x=g[g.key==k]
        maps[k]=x[sy+['raw_DBC','stock_rc','limit']].values
        assert x.signal.tolist()==[a.days[j] for j in a.marks]
        assert np.max(abs(a.limit-maps[k][:,9]))<1e-9
    for k in ['ROOM','FIRST']:
        assert np.max(abs(a.build_targets(k)[:,:9]-maps[k][:,:9]))<1e-8
    for k in keys[4:-1]:
        ans=[]
        for i,t in enumerate(a.marks):
            q,rec=make(i,spec.loc[k],{j:maps[j][i] for j in anchors},a.ret[t-209:t+1])
            audit.append(dict(key=k,signal=a.days[t],**rec))
            ans.append(q)
        maps[k]=np.array(ans)
    out0('design',audit)
    return maps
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
def run(out):
    out.mkdir(parents=True,exist_ok=True)
    def save(name,d):pd.DataFrame(d).to_csv(out/(name+'.csv'),index=False,encoding='utf-8-sig')
    def zipc(name,d):pd.DataFrame(d).to_csv(out/(name+'.csv.gz'),index=False,compression={'method':'gzip','mtime':0})
    targets=plan(save);reference=read('anchor_returns.csv');assert np.array_equal(a.dates,reference.date)
    rr={};daily={};orders=[];checks=[];main=[];goals=[];refs={}
    for k in keys:
        if k=='WALK':targets[k]=walk(targets,rr,save)
        goal=targets[k];base={}
        for i,t in enumerate(a.marks):
            w=goal[i,:7];hist=a.ret[t-209:t+1]
            C=a.st.covariance(hist,.25)
            rc=w*(C@w)/(w@C@w)
            assert abs(rc[[0,5]].sum()/rc[:6].sum()-goal[i,8])<2.e-9
            assert goal[i,8]<=a.limit[i]+2.e-9
            goals.append(dict(key=k,signal=a.days[t],execution=a.days[t+1],**dict(zip(sy,w)),raw_DBC=goal[i,7],stock_rc=goal[i,8],limit=a.limit[i],**dict(zip(['rc_'+s for s in sy],rc)),vol=np.sqrt(w@C@w*252),tail=es(hist@w)))
        for mode,c in a.costs.items():
            row,tx,err=a.replay(goal,mode,base)
            y=a.changes(row);rr[k,mode]=y
            gap=None
            if k in anchors:
                gap=abs(y-reference[k+'_'+mode]).max()
                assert gap<1e-10,(k,mode,gap)
            checks.append(dict(key=k,mode=mode,balance=err,anchor=gap,gross_drift_days=((row[:,3]+row[:,8])>.65).sum()))
            if mode=='regular':
                daily[k]=row;orders.extend([[k]+z for z in tx])
                book={t:(goal[i,:6],goal[i,7]) for i,t in enumerate(a.marks)}
                backup,_,_=a.core.replay('fund',book,a.start,a.days,a.op,a.cl,a.guard)
                diff=np.max(abs(np.array([b['nav'] for b in backup])-row[:,0]))
                checks[-1]['second_replay_error']=diff
                assert diff<1.e-5
            for name,b in [('full',a.win['全期']),('since2014',a.win['2014起'])]:
                v=a.risk(y,b)
                main.append(dict(key=k,version=spec.loc[k,'version'],mode=mode,bps=c,window=name,**v,**dict(zip(sy,row[b,3:10].mean(0))),
                    stock=(row[b,3]+row[b,8]).mean(),turnover=row[b,1].sum()/yrs(a.dates[b]),fee=row[b,2].sum(),beta=np.cov(y[b],a.stocks_ret[b])[0,1]/np.var(a.stocks_ret[b],ddof=1),
                    target=v['cagr']>.10 and v['max_drawdown']<=ddcap,tail_pass=v['daily_es95']<=bound))
            if mode=='regular':print(k,' '.join(f'{main[-2][v]*100:.4f}' for v in ['cagr','max_drawdown','daily_es95','stock','GLD','IEF']),flush=True)
    save('results',main);save('targets',goals);save('checks',checks)
    save('nav',pd.DataFrame({'date':a.dates,**{k:v[:,0]for k,v in daily.items()}}))
    zipc('orders',pd.DataFrame(orders,columns=['key','signal','execution','monthly','turnover_usd','fee']+sy))
    zipc('returns',pd.DataFrame({'date':a.dates,**{k+'_'+m:v for (k,m),v in rr.items()}}))
    zipc('ledger',pd.concat([pd.DataFrame(z,columns=['nav','turnover','fee']+sy+['pnl_'+b for b in sy]).assign(date=a.dates,key=k) for k,z in daily.items()],ignore_index=True))
    analysis(out,rr,daily,main,goals,save)

def analysis(out,rr,daily,main,goals,save):
    d=a.dates;Y=yrs(d);n=len(d);R=np.stack([rr[k,'regular'] for k in keys],1)
    log=np.log1p(R);annual=np.expm1(log.sum(0)/Y)
    stats=pd.DataFrame(main);base=stats[stats.window=='full'];g=pd.DataFrame(goals)
    z=base[base['mode']=='regular'].set_index('key')
    assert np.max(abs(annual-z.loc[keys].cagr.values))<1e-10
    full_bad=np.argsort(R[:,N])[:int(np.ceil(.05*n))]
    spy_bad=np.argsort(a.stocks_ret)[:len(full_bad)]
    parts=[];window=[];match=[];influence=[];tail=[];boot=[];linked=[]
    def scale(v,tgt):
        if v.std()<=tgt+1e-15:return 1.,v
        b=fit(lambda x:(a.rf+x*(v-a.rf)).std()<=tgt)
        return b,a.rf+b*(v-a.rf)
    event=pd.read_csv(root/'parent/windows.csv')
    yrs0={str(t):a.yr==t for t in np.unique(a.yr)}
    for j,k in enumerate(keys):
        v=R[:,j];rows=daily[k]
        before=np.r_[1.e5,rows[:-1,0]]
        pnl=np.c_[rows[:,10:],-rows[:,2]]/before[:,None]
        assert np.max(abs(pnl.sum(1)-v))<1.e-9
        ix=np.argsort(v)[:len(full_bad)]
        euler=g[g.key==k][['rc_'+s for s in sy]].values
        comp=pnl*np.divide(log[:,j],v,out=np.ones(n),where=v!=0)[:,None]
        linked.append(comp)
        dd=1-np.r_[1.e5,rows[:,0]]/np.maximum.accumulate(np.r_[1.e5,rows[:,0]])
        end=np.argmax(dd);begin=np.argmax(np.r_[1.e5,rows[:end,0]])
        worst=np.c_[rows[begin:end,10:],-rows[begin:end,2]].sum(0)/before[begin]
        assert abs(worst.sum()+dd.max())<1.e-9
        for i,s in enumerate(sy+['fee']):
            parts.append(dict(key=k,asset=s,mean_weight=rows[:,3+i].mean() if i<7 else None,mean_rc=euler[:,i].mean() if i<7 else None,annual_log=comp[:,i].sum()/Y,
                    own_tail=pnl[ix,i].mean(),full_tail=pnl[full_bad,i].mean(),spy_tail=pnl[spy_bad,i].mean(),worst_drawdown=worst[i],stock_shock_annuity=pnl[spy_bad,i].sum()))
        same=(pnl[:,0]+pnl[:,5]<0)&(pnl[:,3]<0)&(pnl[:,4]<0)
        tail.append(dict(key=k,days=len(ix),common_loss_days=same[ix].sum(),share=v[ix][same[ix]].sum()/v[ix].sum(),full_es=-v[full_bad].mean(),spy_bad=v[spy_bad].mean(),bond_bad=pnl[spy_bad,1:3].mean(0).sum(),joint_worst=worse(v),active_limit=(g[g.key==k].stock_rc>=g[g.key==k].limit-1.e-8).sum()))
        for label,t in {**a.win,**yrs0}.items():
            q=a.risk(v,t)
            window.append(dict(key=k,window=label,**q,vs_FULL=log[t,j].sum()-log[t,N].sum(),vs_FIRST=log[t,j].sum()-log[t,1].sum()))
            if label in yrs0 or label in event.window.values[3:]:
                for b in [1,N]:
                    gain=log[:,j]-log[:,b]
                    influence.append(dict(key=k,ref=keys[b],kind='year' if label in yrs0 else 'event',name=label,log_delta=gain[t].sum(),ex_wealth=np.expm1(gain[~t].sum())))
        for b in [1,N]:
            tgt=min(v.std(),R[:,b].std());av,x=scale(v,tgt);aq,y=scale(R[:,b],tgt)
            assert abs(x.std()-y.std())<1.e-12
            test=a.risk(x,a.win['全期']);ref=a.risk(y,a.win['全期'])
            match.append(dict(key=k,ref=keys[b],factor=av,ref_factor=aq,**test,ref_cagr=ref['cagr'],delta=test['cagr']-ref['cagr']))
    save('sleeves',parts);save('windows',window);save('influence',influence);save('equal_vol',match);save('tail',tail)
    diffs=[]
    for j,k in enumerate(keys):
        for b in [1,N]:
            effect=(linked[j]-linked[b]).sum(0)/Y
            diffs.append(dict(key=k,ref=keys[b],**dict(zip(sy+['fee'],effect)),total=effect.sum()))
    save('attribution',diffs)
    impact=pd.DataFrame(influence)
    for span in [21,63,126]:
        rng=np.random.default_rng(3103);length=np.minimum(span,n-np.arange(0,n,span))
        c=np.vstack([np.zeros(len(keys)),np.tile(log,(2,1)).cumsum(0)])
        dist=[]
        for _ in range(100):
            q=rng.integers(n,size=(100,len(length)))
            dist.append(np.expm1((c[q+length]-c[q]).sum(axis=1)/Y))
        sim=np.vstack(dist)
        radius=np.quantile(np.maximum.reduce([abs((sim[:,4:]-sim[:,[b]])-(annual[4:]-annual[b])).max(1) for b in [1,N]]),.95)
        for b in [1,N]:
            for j,k in enumerate(keys[4:],4):
                pair=sim[:,j]-sim[:,b];delta=annual[j]-annual[b]
                lo,hi=np.quantile(pair,[.025,.975])
                boot.append(dict(key=k,ref=keys[b],block=span,delta=delta,lo=lo,hi=hi,corrected_lo=delta-radius,corrected_hi=delta+radius,positive=(pair>0).mean()))
    save('bootstrap',boot)
    def worst_leave(k,kind):
        A=impact[(impact.key==k)&(impact['ref']=='FULL')&(impact.kind==kind)].nlargest(1,'log_delta').iloc[0]
        return A['name'],A.ex_wealth
    score=[]
    for j,k in enumerate(keys):
        best,remain=worst_leave(k,'year');stress,res=worst_leave(k,'event')
        q=z.loc[k]
        low=next((m['corrected_lo'] for m in boot if m['key']==k and m['ref']=='FULL' and m['block']==63),None)
        eq=next(m['delta'] for m in match if m['key']==k and m['ref']=='FULL')
        robust=True
        for mode in ['high','shares','weight']:
            p=base[base['mode']==mode].set_index('key')
            robust &= (p.loc[k,'max_drawdown']<=ddcap and p.loc[k,'cagr']>p.loc['FULL','cagr'])
        pos=sum((log[mask,j]-log[mask,N]).sum()>0 for mask in [a.win['2008-15'],a.win['2016-20'],a.win['2021起']])
        stable=bool(q.target and q.tail_pass and robust and remain>0 and res>0 and pos>=2 and low and low>0 and eq>0)
        h=dict(key=k,name=spec.loc[k,'name'],version=spec.loc[k,'version'],terminal=daily[k][-1,0],target=q.target,tail_pass=q.tail_pass,stable=stable)
        for col in ['cagr','max_drawdown','sortino','calmar','sharpe','daily_es95','beta','stock','BIL','volatility','turnover']:
            h[col]=q[col]
            for b in anchors[:3]:h['vs_'+b+'_'+col]=q[col]-z.loc[b,col]
        score.append(dict(**h,positive_windows=pos,pressure=robust,eq_vol_vs_full=eq,year=best,ex_year=remain,event=stress,ex_event=res,lower=low))
    save('screen',score)
    print('complete',len(score),'target',sum(y['target']for y in score),'stable',sum(y['stable']for y in score))
def worse(v):
    return v.min()
if __name__=='__main__':
    c=argparse.ArgumentParser()
    c.add_argument('--out',type=Path,default=root/'replay')
    run(c.parse_args().out)


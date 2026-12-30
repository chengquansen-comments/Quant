"""主策略商品保护的独立离线比较。读取两个固定上游目录。"""
from pathlib import Path
import csv,hashlib,json,sys,argparse
from datetime import date
import numpy as np,pandas as pd
import decimal
from decimal import Decimal as D
decimal.getcontext().prec=32
root=Path(__file__).resolve().parent
hist=root.parent/'room-goal15'
dec=root.parent/'room-goal15-dec'
if not hist.exists():hist=root.parent/'room_goal15'
if not dec.exists():dec=root.parent/'goal15_dec'
sys.path.insert(0,str(hist))
import study as z
a=z.a;S=z.SY
variants=pd.read_csv(root/'versions.csv').set_index('key');keys=list(variants.index)
def read(f):return pd.read_csv(f,float_precision='round_trip')
def save(out,name,v):
    pd.DataFrame(v).to_csv(out/(name+'.csv'),index=False,encoding='utf-8-sig')
def gz(out,name,v):
    pd.DataFrame(v).to_csv(out/(name+'.csv.gz'),index=False,compression={'method':'gzip','mtime':0})
def init():
    global marks,extra,end,cap,sign,dates
    for file,digest in json.loads((root/'freeze.json').read_text()).items():
        f=hist/file[12:] if file.startswith('room-goal15/') else dec/file[16:] if file.startswith('room-goal15-dec/') else root/file
        assert hashlib.sha256(f.read_bytes()).hexdigest()==digest,f
    z.build()
    end=len(a.cl)-1
    assert a.days[end]=='2026-11-30' and read(hist/'annual_choices.csv').iloc[-1].selected=='FIRST'
    _,_,plan,_,stages=a.core.plan(a.days,a.op,a.cl,a.start)
    last=a.target('FIRST',len(z.W),end,a.cl[-253:],a.ret[-210:])
    q=last[:6].copy();q[4]=last[7]
    marks=z.marks=np.r_[z.marks,end]
    z.W=np.vstack([z.W,q])
    z.covs=np.concatenate([z.covs,[a.st.covariance(a.ret[-210:],.25)*252]])
    a.limit=np.r_[a.limit,plan[-1]['limit']]
    cap=np.array([m['core_DBC']*g['scale'] for m,g in zip(stages,plan)])
    sign=np.array([m['sign_DBC']for m in stages])
    dates=np.array(a.days)[marks]
    assert len(marks)==223
    extra=dict(core=stages[-1]['core_DBC'],momentum=stages[-1]['momentum_DBC'],after_gold=stages[-1]['gold_DBC'],after_tactical=stages[-1]['strength_DBC'],scale=plan[-1]['scale'],before=last[7],protected=last[4],long_mom=a.cl[end-21,4]/a.cl[end-210,4]-1,r21=a.cl[end,4]/a.cl[end-21,4]-1,cap=cap[-1],limit=a.limit[-1])
def build(k,ratio=1.):
    step=0;prev=False
    w=z.W.copy();recs=[];ceiling=[]
    n={'FAST':42,'SLOW':84,'HALF':126}.get(k,63)
    for i,t in enumerate(marks):
        is_on=a.guard[t]
        continuous=i>0 and a.guard[marks[i-1]:t+1].all()
        if not continuous:step=0
        rel=(a.cl[t,4]/a.cl[t-n,4])/(a.cl[t,6]/a.cl[t-n,6])-1.
        raw=w[i,4];g=False;arr=raw
        if k=='CORE':
            g=bool(is_on and sign[i]>0 and raw>cap[i]+1.e-9)
            step=1+int(prev and continuous) if g else 0
            arr=raw-.5*step*max(0.,raw-cap[i]);prev=g
        elif k=='MATCH':arr=raw*ratio
        elif k not in ['BASE','WALK']:
            g=bool(is_on and (k=='BLOCK' or rel<0))
            step=min(2,step+1) if g else (0 if k=='CLEAR' or not is_on else max(0,step-1))
            arr=raw*(1-.25*step)
        w[i,4]=arr
        ceiling.append(raw if k=='PROMPT' else arr)
        recs.append(dict(key=k,signal=dates[i],included=int(i<222),guard=int(is_on),relative=rel,long_sign=sign[i],qualified=int(g),step=step,raw_base=raw,cap=cap[i],raw_approved=arr,restore_cap=ceiling[-1]))
    return w,ceiling,recs
def simulate(k,w,ceilings):
    # 原延卖顺序不变，额外商品削减不用于同次补买其他风险资产。
    units=np.zeros(6);bill=nav=100000.;pending=None;held=np.zeros(6);blocked=np.zeros(6,bool)
    seq=[];values=[];book={t:i for i,t in enumerate(marks)}
    for t in range(a.start-1,end+1):
        if t>=a.start:
            bill*=a.op[t,6]/a.cl[t-1,6]
            if pending is not None:
                units,bill,_,_=a.st.settle(units,bill,pending,a.op[t,:6],.001)
                pending=None
            bill*=a.cl[t,6]/a.op[t,6];nav=units@a.cl[t,:6]+bill
            held=units*a.cl[t,:6]/nav;values.append(nav)
        if t in book:
            i=book[t];q=z.W[i].copy();x=q.copy()
            request=np.zeros(6)
            if k!='WALK':
                request=np.maximum(0.,held-q)*.5*(~blocked);request[4]=0
                buys=(q-held).clip(min=0);buys[4]=0
                cash=max(0.,1-q.sum())
                if request.sum()>cash+buys.sum():request=z.norm(request)*(cash+buys.sum())
                x+=request-z.norm(buys)*max(0.,request.sum()-cash)
            x[4]=w[i,4]
            goal=z.original["WALK"][i].copy() if k=="WALK" and i<222 else z.make(i,x)
            blocked=(goal[:6]>q+1e-9)&(request>0)
            raw=ceilings[i]
            # 正常月末实际权重与日内解除均线保护可补到的上限分别登记。
            goal[7]=raw
            assert goal[8]<=goal[9]+2.e-9 and goal[6]+goal[4]>=raw-1.e-8
            seq.append(goal)
            pending=nav*goal[:6]/a.cl[t,:6]
        elif t<end and raw>0 and a.guard[t]!=a.guard[t-1]:
            pending=units.copy()
            target=min(held[4],raw*.5) if a.guard[t] else held[4]+max(0.,min(raw-held[4],.3-held[4],bill/nav))
            pending[4]=nav*target/a.cl[t,4]
    return np.stack(seq),np.array(values)
def paper(out,panels):
    events=json.loads((dec/'data/distributions.json').read_text(),parse_float=D)
    data=read(dec/'data/prices.csv')
    px={(q.date,q.symbol):[D(str(q.open)),D(str(q.close))]for q in data.itertuples()}
    days=sorted(set(data.date));assert days[0]==dates[-1] and days[1]=='2026-12-01' and days[-1]=='2026-12-29'
    ledger=[];rows=[];hold=[];P=D(100000);fee=D('.001')
    hist0=list(a.cl[-120:,4])
    def earned(s,d):return sum((v['rate'] for v in events if v['symbol']==s and days[1]<v['ex']<=d),D(0))
    for t,d in enumerate(days[1:],1):
        y=earned('DBC',d)-earned('DBC',days[t-1])
        hist0.append(hist0[-1]*float((px[d,'DBC'][1]+y)/px[days[t-1],'DBC'][1]))
        assert np.mean(hist0[-20:])<np.mean(hist0[-120:])
    for k,signal in panels.items():
        if k=='MATCH':continue
        w=signal[-1,:7]
        units=[int(P*D(str(t))/((1+fee)*px[days[0],s][1]))for t,s in zip(w,S)]
        spent=sum(n*px[days[1],s][0]for n,s in zip(units,S))
        cost=fee*spent;cash=P-cost-spent
        assert cash>=0
        hi=P;dd=D(0);vals=[]
        for d in days[1:]:
            sec=sum(n*px[d,s][1]for n,s in zip(units,S))
            dist=sum(n*earned(s,d)for n,s in zip(units,S))
            val=sec+cash+dist
            hi=max(hi,val);dd=max(dd,1-val/hi);vals.append(float(val))
            ledger.append(dict(key=k,date=d,nav=val,pnl=val-P,cumulative=val/P-1,drawdown=1-val/hi))
        if k in ['BASE','WALK']:
            code='L02c' if k=='BASE' else 'WALK'
            q=read(dec/'result/daily.csv')
            np.testing.assert_allclose(vals,q[q.key==code].equity.values,atol=1.e-6,rtol=0)
        gain=D(0);opening=[]
        for j,(s,n) in enumerate(zip(S,units)):
            op=px[days[1],s][0];last=px[d,s][1]
            pnl=n*(last-op+earned(s,d)-op*fee)
            gain+=pnl;opening.append(float(n*op/(P-cost)))
            hold.append(dict(key=k,asset=s,target=w[j],shares=n,opening=op,closing=last,capital=n*op,weight=opening[-1],distribution=n*earned(s,d),cost=n*op*fee,pnl=pnl))
        assert abs(gain-val+P)<D('0.0000001')
        rows.append(dict(key=k,target_DBC=w[4],target_stock=w[0]+w[5],target_BIL=w[6],**dict(zip(S,units)),cash=cash,fee=cost,distributions=dist,nav=val,pnl=gain,ret=gain/P,mdd=dd,rc=signal[-1,8],open_rc=a.rc(np.array(opening),z.covs[-1])))
    save(out,'december',rows);save(out,'december_daily',ledger);save(out,'december_positions',hold)
    (out/'november_signal.json').write_text(json.dumps(extra,indent=2),encoding='utf8')

def run(out):
    out.mkdir(exist_ok=True,parents=True);init()
    panels={};returns={};results=[];controls=[];diary=[];orders=[];daily={};events=[];annual=[];links=[]
    nav=read(dec/'data/history_nav.csv');assert nav.date.tolist()==a.dates.tolist()
    ordv=read(hist/'evidence/targets.csv');years=((date.fromisoformat(a.days[-1])-date.fromisoformat(str(a.dates[0]))).days+1)/365.2425
    for k in keys:
        match=panels['WEAK'][:-1,4].sum()/panels['BASE'][:-1,4].sum() if k=='MATCH' else 1.
        w,ceilings,record=build(k,match)
        seq,y=simulate(k,w,ceilings)
        panels[k]=seq;normal={}
        if k=='MATCH':assert np.isclose(seq[:-1,4].mean(),panels['WEAK'][:-1,4].mean())
        if k in ['BASE','WALK']:
            key='L02c' if k=='BASE' else k
            ref=ordv[ordv.key==key]
            assert abs(seq[:-1,:7]-ref[S].values).max()<1e-8
            assert abs(y-nav[key].values).max()<1e-5
        for i,m in enumerate(record):
            controls.append(dict(**m,**dict(zip(S,seq[i,:7])),rc=seq[i,8],limit=seq[i,9]))
        for mode,bps in a.costs.items():
            raw,tx,err=a.replay(seq[:-1],mode,normal)
            r=a.changes(raw);returns[k,mode]=r
            main=a.win['全期']
            stats=a.risk(r,main)
            old=a.risk(returns['BASE',mode],main)
            results.append(dict(key=k,version=variants.loc[k,'version'],mode=mode,bps=bps,**stats,delta=stats['cagr']-old['cagr'],turnover=raw[:,1].sum()/years,cost=raw[:,2].sum(),stock=raw[:,3].mean()+raw[:,8].mean(),**dict(zip(S,raw[:,3:10].mean(0))),residual=err))
            if mode!='regular':continue
            assert abs(y-raw[:,0]).max()<1e-5
            daily[k]=raw
            orders.extend([[k]+i for i in tx])
            d=np.log1p(r)-np.log1p(returns['BASE',mode])
            before=np.r_[1.e5,raw[:-1,0]]
            parts=np.c_[raw[:,10:],-raw[:,2]]/before[:,None]*np.divide(np.log1p(r),r,out=np.ones_like(r),where=r!=0)[:,None]
            assert abs(parts.sum()-np.log1p(r).sum())<1e-9
            if k=='BASE':ref0=parts
            deltas=(parts-ref0).sum(axis=0)/years
            links.append(dict(key=k,**dict(zip(S+['fee'],deltas)),total=deltas.sum()))
            for name,b in {**a.win,**{str(q):a.yr==q for q in np.unique(a.yr)}}.items():
                annual.append(dict(key=k,window=name,**a.risk(r,b),log_edge=d[b].sum(),remaining_wealth=np.expm1(d[~b].sum())))
            masks=a.guard[a.start-1:-1]
            runs=z.spans(masks)
            for j,(l,h) in enumerate(runs):
                next0=runs[j+1,0] if j+1<len(runs)else len(d)
                events.append(dict(key=k,start=a.dates[l],end=a.dates[h-1],next_guard_or_end=a.dates[next0-1],protected_days=h-l,off_days=next0-h,left=l==0,right=h==len(d) or next0==len(d),protected_log=d[l:h].sum(),off_log=d[h:next0].sum(),both=d[l:next0].sum(),remaining=np.expm1(d.sum()-d[l:next0].sum())))
    paper(out,panels)
    for name,rows in [('targets',controls),('metrics',results),('attribution',links),('windows',annual),('episodes',events)]:save(out,name,rows)
    save(out,'orders',pd.DataFrame(orders,columns=['key','signal','execution','monthly','turnover','fee']+S))
    save(out,'nav',dict(date=a.dates,**{k:v[:,0]for k,v in daily.items()}))
    gz(out,'returns',dict(date=a.dates,**{k+'_'+m:v for (k,m),v in returns.items()}))
    gz(out,'ledger',pd.concat([pd.DataFrame(v,columns=['nav','turnover','fee']+S+['pnl_'+s for s in S]).assign(date=a.dates,key=k)for k,v in daily.items()],ignore_index=True))
    rets=np.stack([returns[k,'regular']for k in keys],axis=1)
    def shrink(r,tgt):
        if r.std()<=tgt:return 1.,r
        lo=0.;hi=1.
        for _ in range(48):
            mid=(lo+hi)/2
            if (a.rf+mid*(r-a.rf)).std()<=tgt:lo=mid
            else:hi=mid
        return lo,a.rf+lo*(r-a.rf)
    stats=[];q0=rets[:,0]
    for j,k in enumerate(keys):
        goal=min(q0.std(),rets[:,j].std())
        s1,b=shrink(q0,goal);s2,c=shrink(rets[:,j],goal)
        assert abs(b.std()-c.std())<1e-10
        stats.append(dict(key=k,scale=s2,base_scale=s1,vol=goal*np.sqrt(252*len(q0)/(len(q0)-1)),equal_vol_delta=a.risk(c,main)['cagr']-a.risk(b,main)['cagr']))
    save(out,'matched',stats)
    lg=np.log1p(rets);n=len(lg)
    delta=np.expm1(lg.sum(0)/years);delta-=delta[0]
    boot=[]
    for block in [21,63,126]:
        length=np.minimum(block,n-np.arange(0,n,block));rng=np.random.default_rng(3103)
        c=np.vstack([np.zeros(len(keys)),np.tile(lg,(2,1)).cumsum(0)])
        allx=[]
        for _ in range(100):
            start=rng.integers(n,size=(100,len(length)))
            v=np.expm1((c[start+length]-c[start]).sum(1)/years)
            allx.append(v-v[:,[0]])
        sim=np.vstack(allx);radius=np.quantile(np.abs(sim[:,1:]-delta[1:]).max(1),.95)
        for j,k in enumerate(keys[1:],1):
            lo,hi=np.quantile(sim[:,j],[.025,.975])
            boot.append(dict(key=k,block=block,delta=delta[j],lo=lo,hi=hi,adj_lo=delta[j]-radius,adj_hi=delta[j]+radius,positive=(sim[:,j]>0).mean()))
    save(out,'bootstrap',boot)
    print(pd.DataFrame(results).query('mode=="regular"')[['key','cagr','max_drawdown','sortino','calmar','sharpe','daily_es95']].round(6).to_string(index=False))
    print(read(out/'december.csv')[['key','SPY','QQQ','DBC','BIL','pnl','mdd','open_rc']].round(6).to_string(index=False))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,default=root/'recomputed')
    run(parser.parse_args().out)


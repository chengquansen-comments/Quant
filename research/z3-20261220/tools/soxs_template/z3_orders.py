"""Counterfactual Z3 execution overlays. No exchange connectivity."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from . import z3_inventory_inputs as inp,z2_short_vol_offset as short
from .backtest_catalog import catalog_lock,read_json
p,g,s=inp.p,inp.p.g,inp.s
gate,x,z=p.gate,p.x,p.z
long=short.long
RUN=inp.ROOT/'z3-orders_20261219'
TAPE=long.INPUTS/'minute_tape.npz'
MAN=long.INPUTS/'market_manifest_native.json'
RULE=inp.ROOT.parent/'research_champions/active_z2_review_execution.json'
STD='Z3.17-x1@0.1.0'
AMP='Z3.17-x1.5@0.1.0'
CONTROLS=(p.BASE,STD,AMP)
CASES={f'Z3.{m}-p{v}@0.1.0':(m,v/100) for m in range(18,22) for v in (80,85,90)}
NAMES=(*CONTROLS,*CASES)
SEED=100000.
SH={k:np.array(v) for k,v in p.SHOCKS.items() if k.startswith('severe')}
TABLE=g.tiers()
MM=np.array([r[1][0] for r in TABLE])
FACTOR=-g.SEVERE+np.sign(-g.SEVERE)*1.05*MM*(1+g.SEVERE)


def fraction(h,add,red,case,size=SEED):
    m,cap=case
    if not m or not np.any(add):
        return 1.
    # No netting a buy and sell in the same symbol across a sign flip.
    start=h+red*({18:1.,19:.5}.get(m,0.))
    if (start+add)@FACTOR<cap-.15 and abs(start+add).sum()<1.2:
        return 1.
    def safe(a):
        return g.stress((start+a*add)[None,:],g.SEVERE,size,TABLE)[0]<=cap
    if safe(1.):return 1.
    if not safe(0.):return 0.
    if m==20:
        return next(t for t in (.75,.5,.25,0.) if safe(t))
    lo,hi=0.,1.
    for _ in range(24):
        mid=(lo+hi)/2
        if safe(mid):lo=mid
        else:hi=mid
    return lo


def runpath(ref,ratio,fee,case,partial=1.,omit=None,switch=None,late=False):
    # Overlay only the P&L of deviations from the frozen compound return stream.
    nav,w=ref
    n=len(w)
    path=np.empty(n);path[0]=nav[0]
    actual=w.copy()
    peak=w.copy()
    halves=w.copy()
    released=np.ones(n)
    waiting=np.zeros(n)
    for i in range(1,n):
        if switch and i-1 in switch:case=switch[i-1]
        r=ratio[i-1]
        anchor=nav[i]/nav[i-1]
        before=anchor+(actual[i-1]-w[i-1])@(r-1)
        assert before>0
        held=actual[i-1]*r/before
        goal=w[i-int(late)]
        keep=p.overlap(held,goal)
        add=goal-keep
        red=keep-held
        f=1. if omit and omit[0]<=i<omit[1] else fraction(held,add,red,case)
        released[i]=f
        peak[i]=held+f*add
        halves[i]=held+.5*f*add
        # Partial unwind only on rotation days. Residual is re-netted next session.
        done=partial if abs(add).sum()>1e-10 and abs(red).sum()>1e-10 else 1.
        new=peak[i]+done*red
        waiting[i]=abs((1-f)*add).sum()+abs((1-done)*red).sum()
        bench_turn=abs(w[i]-w[i-1]*r/anchor).sum()
        change=fee*(abs(new-held).sum()*before-bench_turn*anchor)
        path[i]=path[i-1]*(before-change)
        actual[i]=new
    return path,actual,peak,halves,released,waiting


def shock(a,dates):
    return {n:g.overview(g.stress(a,v,SEED,TABLE),dates) for n,v in SH.items()}


def native_inputs(panel,meta,clocks,tail):
    names=g.SYMS
    with np.load(TAPE) as m:
        a=np.stack([m[n] for n in names],axis=1)
    start=long.feed.START
    minute=60000
    day=86400000
    slots=lambda t:(t-start)//minute
    fees={(t,j):r*b for t,j,r,b in panel['funding']}
    for n,rows in meta['funding'].items():
        for f in rows:
            fees[(int(f['fundingTime'])//minute*minute,names.index(n))]=float(f['fundingRate'])*float(f['markPrice'])
    for file in tail:
        for n,rows in read_json(file)['assets'].items():
            for f in rows['fundingRate']:
                fees[(int(f['fundingTime'])//minute*minute,names.index(n+'USDT'))]=float(f['fundingRate'])*float(f['markPrice'])
    funding=np.zeros((len(a),7))
    for (t,j),v in fees.items():
        if 0<=slots(t)<len(a):funding[slots(t),j]=v
    daily=panel['dates'][-95:]
    assert clocks[daily[0]][1]==start and slots(clocks[daily[-1]][1])==len(a)
    filters=[meta['filters'][n] for n in names]
    tick=np.array([float(v['PRICE_FILTER']['tickSize']) for v in filters])
    lot=np.array([float(v['LOT_SIZE']['stepSize']) for v in filters])
    minimum=np.array([float(v['MIN_NOTIONAL']['notional']) for v in filters])
    cfg=read_json(RULE)['offset']['by_sleeve']
    warm=read_json(short.RUN/'warmup.json')['symbols']
    terms=[]
    for i,d in enumerate(daily[:-1]):
        end=clocks[d][1]
        morn=(end//day+1)*day
        op,nextend=clocks[daily[i+1]]
        depth=[]
        for j,n in enumerate(names):
            kind='crypto' if j<4 else 'V7'
            rule=cfg[kind]
            bands=[]
            for b in range(3):
                if j<4:
                    right=end-b*day
                    left=right-day
                else:
                    left,right=clocks[panel['dates'][len(panel['dates'])-95+i-b]]
                if left<start:
                    val=warm[n][str(right)]['range_variance']
                else:
                    block=a[slots(left):slots(right),j]
                    val=np.log(max(block[:,1])/min(block[:,2]))**2/(4*np.log(2))
                bands.append(val)
            depth.append(np.clip(rule['multiplier']*np.sqrt(np.mean(bands)),rule['minimum'],rule['maximum']))
        terms.append((slots(end),slots(morn),slots(op),slots(nextend),np.array(depth)))
    return a,funding,terms,tick,lot,minimum


def native(inputs,w,case,cost,lag):
    # Minute tape only determines fill eligibility and mark P&L.
    a,funding,terms,tick,lot,minimum=inputs
    fee=x.Z1.FEES[cost]
    participation=.01 if cost=='main' else .005
    price=a[0,:,0]
    qty=np.trunc(w[0]*SEED/price/lot)*lot
    cash=SEED-qty@price
    nav=[SEED];logs=[];peaks=[];endpoints=[];blocked=0
    for i,(t,m,o,e,offset) in enumerate(terms):
        anchor=a[t-1,:,3] if t else a[0,:,0]
        cash-=qty@funding[t:m].sum(axis=0)
        px=a[m,:,0]
        eq=cash+qty@px
        goal=w[max(0,i-lag+1)]*nav[-1]/anchor
        held=qty*px/eq
        target=goal*px/eq
        keep=p.overlap(held,target)
        f=fraction(held,target-keep,keep-held,case,eq)
        blocked+=int(f<1)
        request=(keep+f*(target-keep)-held)*eq/px
        request=np.trunc(request/lot)*lot
        request[(abs(request*px)<minimum)&(request*qty>=0)]=0.
        peaks.append((qty*px+np.where(request*qty>=0,request*px,0.))/eq)
        # Integrate executed quantities and funding at the actual simulated fill times.
        changes={}
        for j,r in enumerate(request):
            if not r:continue
            buy=r>0
            deadline=min(e,m+1440) if j<4 else e
            stages=[(m,deadline,offset[j])]
            if j<4 and m<o<deadline:
                stages=[(m,o,offset[j]),(o,deadline,.005)]
            remaining=abs(r)
            count=0
            value=0.
            for begin,stop,dep in stages:
                if remaining<lot[j]*.5:break
                limit=long.j.passive_price(anchor[j],a[begin,j,0],buy,dep,tick[j])
                data=a[begin+1:stop-1,j]
                available=np.where(data[:,1]<limit,data[:,4]-data[:,5],0.) if buy else np.where(data[:,2]>limit,data[:,5],0.)
                for h in np.flatnonzero(available*participation>=lot[j]):
                    amount=min(remaining,np.floor(available[h]*participation/lot[j])*lot[j])
                    at=begin+2+int(h)
                    changes.setdefault(at,[]).append((j,amount if buy else -amount,limit))
                    remaining-=amount
                    count+=1
                    value+=amount*limit
                    if remaining<lot[j]*.5:break
            logs.append([i,j,float(r),float(abs(r)-remaining),float(value),float(remaining*anchor[j]),float(abs(r)*anchor[j]),count])
        prev=m
        for at,fills in sorted(changes.items()):
            cash-=qty@funding[prev:at].sum(axis=0)
            for j,q,price in fills:
                qty[j]+=q
                cash-=q*price+abs(q*price)*fee
            prev=at
            mark=a[at-1,:,3]
            endpoints.append((qty*mark,cash+qty@mark))
        cash-=qty@funding[prev:e].sum(axis=0)
        nav.append(float(cash+qty@a[e-1,:,3]))
        assert nav[-1]>0
    n=np.array(nav)
    pos,eq=map(np.asarray,zip(*endpoints))
    pressure=g.stress(pos/eq[:,None],SH['severe110'],eq,TABLE)
    return dict(total=float(n[-1]/n[0]-1),dd=float(max(1-n/np.maximum.accumulate(n))),orders=len(logs),
        partial=sum(0<v[3]<abs(v[2])-1e-8 for v in logs),split=sum(v[-1]>1 for v in logs),
        unfilled=sum(v[3]==0 for v in logs),filled=sum(v[4] for v in logs),residual=sum(v[5] for v in logs),
        coverage=1-sum(v[5] for v in logs)/sum(v[6] for v in logs),blocked=blocked,
        worst_fill_buffer=float(1-pressure.max()),nav=nav,logs=logs)


def run():
    prior=p.z.pool.shared.old.verified(p.RUN)
    panel=read_json(inp.PANEL)
    dates=panel['dates']
    ratio=np.asarray(panel['ratio'])
    meta=read_json(MAN)
    assert x.Z1.digest(TAPE)==meta['minute_tape_sha256']
    clocks=x.PH.F.schedule(dates[0],dates[-1])
    tail=[long.j.v7.weather.REPORTS/('v7_'+d.replace('-','')+'_close_inputs')/'binance_completed_session.json' for d in dates if d>'2026-11-25']
    files=[Path(__file__),Path(inp.__file__),Path(p.__file__),inp.PANEL,MAN,TAPE,RULE,g.TIERS,short.RUN/'warmup.json',*tail]
    prev=read_json(p.RUN/'protocol.json')
    assert x.Z1.digest(g.TIERS)==prev['data_visibility']['tiers']
    protocol=dict(strategy_id='z3-orders',strategy_version='0.1.0',baseline=p.BASE,controls=CONTROLS,variants=CASES,
        windows=[dates[0],dates[-95],dates[-1]],capital=SEED,costs=x.Z1.FEES,
        parameters=dict(shocks={k:v.tolist() for k,v in SH.items()},parent=STD,
         support='预查80/85/90点重叠压力以上主成本21/10/5天分5/5/3段，压成本24/11/6天分6/6/4段。原生无80点事件。三档均列，中心85。',
         modes='18按旧仓全平后核算，19假设一半已退，20按全未退四档向下取整，21全未退连续反求。未成交次日重核，不自动放行。仅新增数量受约束。'),
        execution='长窗原日级信号和基准净收益冻结，用收盘权重经价格和权益漂移后识别数量增减，按差额补记盈亏及换手成本。旧仓全平、退出50%、完全未退，后两者只施加于同时增减的交易日。另测全部目标延迟一次共同收盘。仅情景。短窗纽约共同收盘目标次日北京08挂，另测晚一个共同信号，开盘仅加密余量改0.5%，加密最迟24小时且共同收盘截断，V7共同收盘终止。分钟穿价参与1%/0.5%，只模拟成交，不产生信号。',
        scoring='全平双成本较低Calmar，6/8块，60预热504训练每126重选，同机制相邻档。相隔五空日合段撤销，平均敞口对照。双成本与17标准比正常终值不降，正常与延迟新先旧未退110%触线少且最差缓冲改善。无前瞻，历史搜索不全。',
        robustness=gate.ID,data_visibility=dict(prior=prior,files={v.relative_to(x.Z1.REPO).as_posix():x.Z1.digest(v) for v in files}))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        minutes=native_inputs(panel,meta,clocks,tail)
        books=read_json(s.RUN/'ledger.json')
        old=read_json(s.OLD)
        extension=read_json(s.TAIL)['scenario']
        frozen=read_json(p.RUN/'ledger.json')
        results,ledger,daily,refs={},{},{},{}
        for c,b in books.items():
            assert b['dates']==dates
            ctx=g.reconstruct(b,c,old[c],extension[c],1)
            refs[c]={}
            for k in CONTROLS:
                sim=p.replay(b,ctx,TABLE,SEED,k)
                np.testing.assert_allclose(sim[0],frozen[c][k]['nav'],rtol=1e-11)
                refs[c][k]=sim[:2]
            base=refs[c][p.BASE][0]
            fee=x.Z1.FEES[c]
            ledger[c],results[c],matrix={},{},[]
            for key in NAMES:
                ref=refs[c].get(key,refs[c][STD])
                case=CASES.get(key,(0,1.))
                v=runpath(ref,ratio,fee,case)
                nav,w,peak,halves,release,unfilled=v
                if key in CONTROLS:
                    np.testing.assert_allclose(nav,ref[0],rtol=1e-10)
                u=dict(full=z.stats(dates,nav,base),gross=float(abs(w).sum(axis=1).mean()),blocked=int(sum(release<1)),
                       close=shock(w,dates),peak=shock(peak,dates),half_fill=shock(halves,dates),
                       vs17=float(nav[-1]/refs[c][STD][0][-1]-1))
                for tag,done,late in [('partial',.5,False),('stuck',0.,False),('delay',1.,True),('delay_partial',.5,True)]:
                    data=runpath(ref,ratio,fee,case,done,late=late)
                    u[tag]=dict(full=z.stats(dates,data[0],base),peak=shock(data[2],dates),close=shock(data[1],dates),
                                pending=float(np.mean(data[-1])))
                u['native']={}
                for lag in (1,2):
                    u['native'][str(lag)]=native(minutes,ref[1][-95:],case,c,lag)
                if key in CASES:
                    matrix.append(np.diff(nav)/nav[:-1])
                    u['windows']={f'{n}-{side}':gate.windows(dates[60:],nav[60:],base[60:],n,side=='tail') for n in (126,252) for side in ('head','tail')}
                    gross=abs(refs[c][p.BASE][1]).sum(axis=1)
                    matched=g.p.dyn.prior.scale(base,gross,fee,u['gross']/gross.mean())[0]
                    u['matched']=z.stats(dates,matched,base)
                    active=np.flatnonzero(release<1)
                    events,omissions={},{}
                    delta=np.diff(np.log(nav/ref[0]))
                    for seg in np.split(active,np.where(np.diff(active)>6)[0]+1):
                        if not len(seg):continue
                        i,j=int(seg[0]),int(seg[-1])+1
                        events[dates[i]]=float(delta[i-1:j].sum())
                        other=runpath(ref,ratio,fee,case,omit=(i,j))[0]
                        omissions[dates[i]]=float(other[-1]/ref[0][-1]-1)
                    u.update(events=events,omitted_vs17=omissions,concentration=gate.concentration(events))
                ledger[c][key]=dict(nav=nav.tolist(),release=release.tolist(),peak110=g.stress(peak,SH['severe110'],SEED,TABLE).tolist())
                results[c][key]=u
                print(c,key,round(u['vs17'],4),u['peak']['severe110']['days'],flush=True)
            daily[c]=np.column_stack(matrix)[60:]
        picks={}
        for i in range(564,len(dates)-1,126):
            def score(k):
                return min(p.engine.nav_stats(t[k]['nav'][60:i+1],dates[60:i+1])['calmar'] for t in ledger.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for c,t in ledger.items():
            selected=runpath(refs[c][STD],ratio,x.Z1.FEES[c],CASES[next(iter(CASES))],switch={i+1:CASES[k] for i,k in picks.items()})[0]
            walk[c]={k:p.engine.nav_stats(v[564:],dates[564:]) for k,v in [('selected',selected),*((k,t[k]['nav']) for k in CONTROLS)]}
        pbo={str(n):gate.audit.pbo(daily,n,list(CASES)) for n in (6,8)}
        def improves(k):
            return all(t[k]['full']['calmar']>t[p.BASE]['full']['calmar'] for t in results.values())
        audit={}
        for i,(k,(m,r)) in enumerate(CASES.items()):
            neighbors=[o for o,(a,b) in CASES.items() if a==m and abs(abs(r-b)-.05)<1e-6]
            dsr={c:gate.dsr(v,i,len(CASES)) for c,v in daily.items()}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in results.items()},dsr,pbo['8']['pbo'],[improves(o) for o in neighbors],
                all(t[k]['full']['calmar']>t[k]['matched']['calmar'] for t in results.values()),
                all(t[k]['delay']['full']['calmar']>t[p.BASE]['delay']['full']['calmar'] for t in results.values()),improves(k),
                walk_forward=all(v['selected']['calmar']>v[p.BASE]['calmar'] for v in walk.values()),
                original_limits=all(t[k]['vs17']>=0 for t in results.values()))
            def protects(t):
                def better(a,b):
                    x,y=a['peak']['severe110'],b['peak']['severe110']
                    return x['days']<y['days'] and x['min_buffer']>y['min_buffer']
                return t[k]['vs17']>=0 and better(t[k],t[STD]) and better(t[k]['delay'],t[STD]['delay'])
            audit[k].update(dsr=dsr,neighbors=neighbors,insurance=all(protects(t) for t in results.values()))
        lines=['# Z3.18 至 Z3.21 数量与挂单 v0.1.0','','长窗情景覆盖，原生分钟窗独立核算。110% 为新先旧后瞬时冲击。','',
          '|版本|成本|年化|回撤|相对17终值|限增日|110%天数|最低缓冲|延迟110%天数|延迟最低缓冲|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        for k in NAMES:
            for c,t in results.items():
                a=t[k]
                h,d=a['peak']['severe110'],a['delay']['peak']['severe110']
                lines.append(f"|{k}|{c}|{a['full']['cagr']:.2%}|{a['full']['drawdown']:.2%}|{a['vs17']:+.2%}|{a['blocked']}|{h['days']}|{h['min_buffer']:+.2%}|{d['days']}|{d['min_buffer']:+.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(lines)+'\n').encode())
        p.jm8_v11.write_frozen(RUN/'ledger.json',dict(dates=dates,paths=ledger))
        p.jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),
            artifacts_sha256={v:x.Z1.digest(RUN/v) for v in ('report.md','ledger.json')},results=results,pbo=pbo,audit=audit,walk=walk,picks=picks))


if __name__=='__main__':
    run()


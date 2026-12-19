"""Z3.66-68: independent BTC trend short engine, netted against the unchanged long book."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from . import z3_risk_source as earlier,z3_bear as historic
from . import z3_short_lots as engine
from .z3_risk_source import tape,h,inp,p,d,s,x,g,z,src,SEED,read_json,catalog_lock,gate,ROOT,PREV,HIGH,economic

RUN=ROOT/'z3-btc-short-final_20261219'
OFF='Z3.51-no-short@0.1.0'
FREE='Z3.51-free-short@0.1.0'
LENGTHS=(21,42,63)
CASES={f'Z3.{m}-n{n}@0.1.0':(m,n) for m in (66,67,68) for n in LENGTHS}
NAMES=(HIGH,OFF,FREE,*CASES)
WARM=126
TAGS=('normal','delay','small','half','lock5')
TZ=timezone(timedelta(hours=8))


def plans(prices):
    log=np.log(prices)
    r=np.diff(log)
    out={}
    for key,(mode,n) in {FREE:(0,63),**CASES}.items():
        live=False
        size=0.
        above=0
        flow=np.zeros(len(log))
        for i in range(WARM,len(log)-1):
            def trend(k):
                a=r[i-k:i]
                return np.tanh(a.sum()/max(1e-10,np.linalg.norm(a)))
            spot=log[i]
            fast=log[i-n:i].mean()
            slow=log[i-2*n:i].mean()
            strength=max(0.,-(trend(n)+trend(n*2))/2)
            # Positive BTC semivolatility is adverse to a short.
            up=np.sqrt(np.mean(np.maximum(r[i-21:i],0.)**2))
            budget=min(.60,.01/max(up,1e-8))
            confirm=True
            if mode in (0,66):
                live=strength>0.
                target=strength*(.60 if not mode else budget)
            elif mode==67:
                if not live and spot<min(log[i-n:i]):live=True
                line=log[i-n//2:i].mean()
                above=above+1 if spot>line else 0
                if above>=2:live=False
                confirm=spot<=line
                target=budget if live else 0.
            else:
                if not live and spot<fast<slow:live=True
                if fast>=slow or spot>=slow:live=False
                confirm=spot<fast
                target=budget*(1. if confirm else .5) if live else 0.
            if mode and live and not confirm:target=min(size,target)
            size+=np.clip(target-size,-(.10 if mode else .05),.05)
            flow[i+1]=size
        out[key]=flow
    return out


def targets_load():
    srcbook=read_json(src.TARGETS/'ledger.json')
    signals=read_json(h.INPUT/'ledger.json')
    dates=srcbook['dates']
    prices=read_json(inp.PANEL)
    assert dates==signals['dates']==prices['dates']
    btc=np.array(prices['prices'])[:,0]
    intent=plans(btc)
    for stop in (128,252,504,756,1008,1150,1260):
        prefix=plans(btc[:stop])
        for key in intent:np.testing.assert_allclose(prefix[key],intent[key][:stop],rtol=0,atol=1e-12)
    result={}
    for cost,t in srcbook['paths'].items():
        base=np.array(t[HIGH]['target'])
        hedge=np.array(signals['paths'][cost]['hedge'])
        assert abs(hedge[:,1:]).max()<1e-10 and max(hedge[:,0])<1e-10
        underlying=base.copy()
        underlying[:,0]-=hedge[:,0]
        assert underlying[:,0].min()>-1e-10 and base[0,0]==0
        cap=np.maximum(0.,.85-historic.pressure(underlying,g.SEVERE))/.55
        # Never take a larger independent short simply because a BTC long nets it out.
        w={HIGH:base,OFF:underlying}
        for k,desired in intent.items():
            w[k]=underlying.copy()
            w[k][:,0]-=np.minimum(desired,cap)
            np.testing.assert_array_equal(w[k][:,1:],base[:,1:])
        result[cost]=(w,np.array(t[HIGH]['semi']))
    return dates,result,intent


def ratios(vals):
    v=np.array(vals)
    positive=v[v>0];negative=-v[v<0]
    return dict(n=len(v),wins=len(positive),losses=len(negative),win=float(np.mean(v>0)) if len(v) else None,
                avg_win=float(positive.mean()) if len(positive) else None,avg_loss=float(negative.mean()) if len(negative) else None,
                payoff=float(positive.mean()/negative.mean()) if len(positive)*len(negative) else None,
                mean=float(v.mean()) if len(v) else None,profit_factor=float(positive.sum()/negative.sum()) if len(negative) else None)


def trades(data,book,fee):
    tape0,funding,terms,tick,lot,minimum,fidx,groups,origin=data
    def stamp(i):return datetime.fromtimestamp((origin+i*60000)/1000,TZ).isoformat()
    # Settlement includes funding at the fill stamp in the subsequent holding period.
    cash=0.;qty=0.;cursor=0;now=None;closed=[]
    net=0.;costs=0.;carry=0.
    for oid,j,t,price,amount in book['fills']:
        if j:continue
        assert t>=cursor
        payment=-qty*funding[cursor:t,0].sum()
        carry+=payment
        if now:now['funding']+=float(payment)
        cursor=t
        charge=abs(price*amount)*fee
        costs+=charge
        previous=qty
        qty+=amount
        if abs(qty)<lot[0]/2:qty=0.
        assert previous*qty>=0
        net-=amount*price
        if previous==0 and qty<0:
            now=dict(open=stamp(t),sold=0.,bought=0.,fees=0.,funding=0.,fills=0)
        if now:
            now['fills']+=1
            now['fees']+=charge
            now['sold' if amount<0 else 'bought']+=abs(amount*price)
            if qty==0:
                now['exit']=stamp(t)
                now['pnl']=now['sold']-now['bought']+now['funding']-now['fees']
                now['return']=now['pnl']/now['sold']
                closed.append(now)
                now=None
    payment=-qty*funding[cursor:,0].sum()
    carry+=payment
    if now:
        now['funding']+=float(payment)
        now['quantity']=qty
        now['marked_pnl']=float(now['sold']-now['bought']+qty*tape0[-1,0,3]+now['funding']-now['fees'])
    # Reconcile BTC trading plus mark and ensure every short is balanced.
    btc_pnl=sum(row[7][0] for row in book['ledger'])
    np.testing.assert_allclose(net+qty*tape0[-1,0,3],btc_pnl,rtol=1e-9,atol=.0001)
    stat=ratios([r['return'] for r in closed])
    stat.update(total_net=sum(r['pnl'] for r in closed),fees=sum(r['fees'] for r in closed),funding=sum(r['funding'] for r in closed),
        days=int(sum(row[5][0]<-lot[0]/2 for row in book['ledger'])),open_trade=now,btc_net_all=float(btc_pnl+carry-costs))
    return stat,closed


def protocol():
    parent=read_json(PREV/'protocol.json')
    sources=(PREV,earlier.RUN,src.TARGETS,h.INPUT)
    refs={f.name:z.pool.shared.old.verified(f) for f in sources}
    x.Z1.verify_hashes({x.Z1.REPO/k:v for k,v in read_json(h.cal.prev.RUN/'protocol.json')['data_visibility']['files'].items()})
    x.Z1.verify_hashes({(Path(__file__).parent if k.endswith('.py') else tape.feed.ROOT)/k:v for k,v in parent['data_visibility']['files_extra'].items()})
    files=(Path(__file__),Path(engine.__file__),Path(tape.__file__),Path(historic.__file__),Path(gate.__file__),inp.PANEL)
    return dict(strategy_id='z3-btc-short-lots',strategy_version='0.1.1',baseline=HIGH,controls=[OFF,FREE],variants=CASES,
        capital=SEED,costs=x.Z1.FEES,windows=parent['windows'],scenarios=TAGS,
        parameters=dict(events=parent['parameters']['events'],warmup=WARM,center=42,
        support='原空头额度459个共同收盘，与BTC多头重叠30次。21/42/63下破前低111/71/57天，五空日合并34/24/19段。快慢均线倒挂520/567/568日，合并16/9/5段。每次首次最多5点。',
        rules='撤销原BTC空头后重建。空头独立预算=min(0.60,0.01/21日正对数收益均方根)，独立日加5点退10点，另受85%账户压力硬约束。66用n及2n标准化动量tanh负向平均的负部，67跌破n日前低入场、收回半窗均线暂停加仓且两日退出，68价格低于快线且快慢倒挂入场、收复快线只减、收复慢线或金叉退出。均线为前序日收盘几何均值。free保留63/126原动量与双向5点步长只去掉闲置系数。'),
        execution='统一Z3.62.2，零目标按实际持仓整步申报，成交按步长计，所有版本重跑。仅改BTC目标，纽约共同日收盘，独立信号下次共同收盘生效，08被动成交代理。保留原V7日级收益、净额、先平后开、资金费、分档和流动性。胜率为净空从零到平的盈利段比例，盈亏比按每段净损益除累计卖开名义后平均盈利/平均亏损绝对值，浮动损益单列。组合按共同日正收益频率与平均正负收益比另列。',
        scoring='双成本共同Calmar取小排序，126预热后两端126/252；504训练每126重选，按冻结目标连续切换。6/8块PBO与DSR仅同一修正账本9组，旧账本27组单列，去除及解除约束仅对照。继承危机分组，交叉撤销最大贡献段；同族邻档、额外延迟、等平均名义、1万规模。须同一门槛双成本过关：年化多20点回撤最多增1点，或逐日回撤少5点年化不降，或年化除逐日回撤提高20%。已见历史无独立前瞻。',
        robustness=gate.ID,data_visibility=dict(hashes=refs,files={f.name:x.Z1.digest(f) for f in files}))


def run():
    assert engine.__name__.endswith('.z3_short_lots')
    proto=protocol()
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',proto)
        dates,targets,intent=targets_load()
        family=list(CASES)
        panel={cost:[] for cost in targets}
        _,ds,data=tape.load(dates)
        assert ds==dates
        print('verified',len(data[0]),flush=True)
        results={};ledger={}
        def simulate(cost,k,tag='normal',skip=None,choices=None,risk=False,full=False):
            plans,v=targets[cost]
            w=plans[k]
            if skip:
                w=w.copy();w[skip[0]:skip[1]]=plans[HIGH][skip[0]:skip[1]]
            if choices:
                w=w.copy()
                for i,name in choices.items():w[i+1:i+127]=plans[name][i+1:i+127]
            return engine.replay(data,dates,w,v,x.Z1.FEES[cost],k,tag='normal' if tag=='small' else tag,
                                 risk=risk,full=full,seed=10000. if tag=='small' else SEED)
        for cost in targets:
            t=results[cost]={};l=ledger[cost]={}
            for k in NAMES:
                a=t[k]={};b=l[k]={}
                for tag in TAGS:
                    v,book=simulate(cost,k,tag,risk=tag=='normal',full=tag=='normal')
                    a[tag]=v
                    if tag=='normal':
                        nav=np.array(book['nav'])
                        assert abs(book['calendar'][-1]-nav[-1])<1e-7
                        a['short'],b['trades']=trades(data,book,x.Z1.FEES[cost])
                        a['portfolio']=ratios(np.diff(nav)/nav[:-1])
                        a['turn']=float(sum(row[11]/row[2] for row in book['ledger']))
                        a['fees']=float(-sum(row[10] for row in book['ledger']))
                        b.update({n:book[n] for n in ('nav','gross','calendar')})
                        b['btc_target']=targets[cost][0][k][:,0].tolist()
                        b['btc_fills']=[v for v in book['fills'] if v[1]==0]
                    else:b[tag]=book['nav']
                print(cost,k,round(a['normal']['cagr'],4),round(a['normal']['calendar_dd'],4),a['short']['n'],flush=True)
                if k==HIGH:continue
                if k in CASES:panel[cost].append(np.diff(nav)/nav[:-1])
                base=np.array(l[HIGH]['nav'])
                a['normal']['capture']=z.stats(dates,nav,base)['capture']
                a['screen']=economic(a['normal'],t[HIGH]['normal'])
                a['comparison']=d.compare(l,k,HIGH,dates,x.Z1.FEES[cost])
                a['windows']={f'{n}-{side}':gate.windows(dates[WARM:],nav[WARM:],base[WARM:],n,side=='tail') for n in (126,252) for side in ('head','tail')}
                delta=np.diff(np.log(nav/base))
                values={dates[i]:float(delta[i:j].sum()) for i,j in proto['parameters']['events']}
                a.update(events=values,concentration=gate.concentration(values))
        matrix={c:np.column_stack(a)[WARM:] for c,a in panel.items()}
        pbo={str(n):gate.audit.pbo(matrix,n,family) for n in (6,8)}
        pbo['new']=gate.audit.pbo({c:a[:,-len(CASES):] for c,a in matrix.items()},8,list(CASES))
        picks={}
        for i in range(WARM+504,len(dates)-1,126):
            def score(k):return min(p.engine.nav_stats(v[k]['nav'][WARM:i+1],dates[WARM:i+1])['calmar'] for v in ledger.values())
            picks[i]=max(CASES,key=score)
        walk={}
        for cost,l in ledger.items():
            selected=simulate(cost,HIGH,choices=picks)[1]['nav']
            walk[cost]={k:p.engine.nav_stats(v[631:],dates[631:]) for k,v in [('selected',selected),*((k,l[k]['nav']) for k in NAMES)]}
        def beats(k,tag='normal'):return all(t[k][tag]['calmar']>t[HIGH][tag]['calmar'] for t in results.values())
        audit={}
        for k,(mode,n) in CASES.items():
            lengths=[v for m,v in CASES.values() if m==mode]
            near=[o for o,(m,v) in CASES.items() if m==mode and abs(lengths.index(v)-lengths.index(n))==1]
            best={t[k]['concentration']['best'] for t in results.values()}-{None}
            dsr={c:gate.dsr(v,family.index(k),len(family)) for c,v in matrix.items()}
            large=any(all(t[k]['screen'][i] for t in results.values()) for i in range(3))
            for cost,t in results.items():
                t[k]['omit']={dates[i]:simulate(cost,k,skip=(i,j))[0] for i,j in proto['parameters']['events'] if dates[i] in best}
            audit[k]=gate.decide({c:t[k]['windows'] for c,t in results.items()},dsr,pbo['8']['pbo'],[beats(o) for o in near],
                all(t[k]['normal']['calmar']>t[k]['comparison']['matched']['calmar'] for t in results.values()),
                beats(k,'delay'),beats(k),independent_events={c:t[k]['events'] for c,t in results.items()},
                omissions={c:{day:v['calmar']>t[HIGH]['normal']['calmar'] for day,v in t[k]['omit'].items()} for c,t in results.items()},
                walk_forward=all(v['selected']['calmar']>v[HIGH]['calmar'] for v in walk.values()),original_limits=large)
            audit[k].update(dsr=dsr,neighbors=near,large=large)
        lines=['# Z3.66 至 Z3.68 独立BTC空头 v0.1.1','','|版本|成本|情景|年化|逐日回撤|共同回撤|共同Calmar|夏普|平均名义|','|---|---|---|---:|---:|---:|---:|---:|---:|']
        for tag in TAGS:
            for k in NAMES:
                for cost,t in results.items():
                    v=t[k][tag]
                    lines.append(f"|{k}|{cost}|{tag}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['drawdown']:.2%}|{v['calmar']:.3f}|{v['sharpe']:.3f}|{v['gross']:.2%}|")
        save(proto,dict(results=results,pbo=pbo,audit=audit,picks=picks,walk=walk),dict(dates=dates,paths=ledger,features={k:v.tolist() for k,v in intent.items()}),lines)


def save(proto,out,ledger,lines,folder=RUN):
    import json
    def encode(v):return json.loads(json.dumps(v,default=lambda n:n.item(),allow_nan=False))
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())
    p.jm8_v11.write_frozen(folder/'ledger.json',encode(ledger))
    p.jm8_v11.write_frozen(folder/'results.json',dict(strategy_id=proto['strategy_id'],strategy_version=proto['strategy_version'],
        protocol_sha256=x.Z1.digest(folder/'protocol.json'),artifacts_sha256={v:x.Z1.digest(folder/v) for v in ('report.md','ledger.json')},**encode(out)))


if __name__=='__main__':run()


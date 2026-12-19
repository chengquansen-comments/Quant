"""Z3.69-71: exit-only tests for b60 with its original signed targets."""
from pathlib import Path
import numpy as np
from tools.data_center.storage import atomic_write
from . import z3_btc_short_lots as parent,z3_short_exit_engine as engine,z3_short_excursion as events
from .z3_btc_short_lots import tape,h,inp,p,d,s,x,g,z,src,SEED,read_json,catalog_lock,gate,ROOT,PREV,HIGH,economic,trades,ratios
RUN=ROOT/'z3-short-exits_20261220'
CASES={f'Z3.{m}-x{n:g}@0.1.0':(m,n) for m in (69,70,71) for n in ((5,10,20) if m==71 else (1.5,2,2.5))}
NAMES=(HIGH,*CASES)
WARM=126
TAGS=('normal','delay','small','half','lock5')


class Exit:
    def __init__(self,key,prices,skip=None,choices=None):
        self.key=key;self.prices=prices;self.skip=skip;self.choices=choices or {}
        self.pos=self.avg=self.pointer=self.stage=0
        self.last=-1;self.events=[];self.low=np.inf;self.cap=None
        self.armed=False

    def __call__(self,i,stamp,fills,goal):
        if i==self.last:return self.cap
        self.last=i
        if i in self.choices:self.key=self.choices[i]
        while self.pointer<len(fills) and fills[self.pointer][2]<stamp:
            _,j,t,px,amount=fills[self.pointer]
            self.pointer+=1
            if j:continue
            prev=self.pos
            self.pos=round(prev+amount,3)
            if self.pos<0 and amount<0:self.avg=(self.avg*prev+amount*px)/self.pos
            if self.pos>=0:self.avg=0.;self.low=np.inf;self.armed=False
        if goal>=0 or self.key==HIGH or (self.skip and self.skip[0]<=i<self.skip[1]):
            self.stage=0;self.cap=None
            return None
        if self.pos>=0 or i<21:return self.cap
        price=self.prices[i]
        self.low=min(self.low,price)
        sigma=np.sqrt(np.mean(np.maximum(0.,np.diff(np.log(self.prices[i-21:i+1])))**2))
        mode,n=CASES[self.key]
        if mode==69:
            self.armed=self.armed or np.log(self.avg/price)>=n*sigma
            hit=self.armed and np.log(price/self.low)>=n*sigma
        elif mode==70:
            hit=np.log(price/self.avg)>=n*sigma
        else:
            ma=np.mean(self.prices[i-n:i])
            hit=price>ma and price>self.prices[i-1]
        if hit and self.stage<3:
            self.stage+=1
            proposed=(.75,.50,0.)[self.stage-1]*abs(self.pos)
            self.cap=min(proposed,self.cap if self.cap is not None else np.inf)
            self.events.append([i,self.stage,float(price),float(self.avg),float(self.low),float(sigma),self.pos,self.cap])
        return self.cap


def protocol():
    meta=parent.protocol()
    meta.update(strategy_id='z3-short-exits',strategy_version='0.1.0',controls=[HIGH],variants=CASES,
      execution='原b60和Z3.62.2不变。共同日收盘只读该时点前成交及BTC日线标记，次日北京08原被动挂法。额外延迟同时作用原目标和退出。只收紧BTC净空，锁存数量上限直到原目标非负。未平不算胜率。',
      scoring='双成本较低共同Calmar，6/8块，联合原9组与新9组；另列新9组。126预热后首尾126/252，504训练126重选，原危机段交叉撤销，邻档、等平均名义、额外延迟、1万规模、退半和冻结。年化增20点且逐日回撤最多增1点、或降回撤5点年化不降、或年化/逐日回撤升20%，同项双成本达标。独立前瞻不足。')
    meta['parameters'].update(support='原两成本各12个已平。含未平，首个在仓日收盘为参照，1.5/2/2.5倍上涨波动反弹约10/9/9段，逆向5/5/4段。少样本。',
        rules='69持仓日收盘盈利达到n倍21期正半波动后，从最低在仓日收盘回升n倍触发，70对实际移动开仓均价逆向n倍，均按对数；71收于此前n日均线上方且较昨日上涨。逐次满足分别将净空数量限制至当时余量的75%、50%、0，期间不再加空。原退出优先。',center=[2,2,10])
    meta['data_visibility']['verified']={f.name:z.pool.shared.old.verified(f) for f in (parent.RUN,events.OUT)}
    meta['data_visibility']['exit_files']={f.name:x.Z1.digest(f) for f in (Path(__file__),Path(engine.__file__))}
    return meta


def run():
    proto=protocol()
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',proto)
        source=read_json(src.TARGETS/'ledger.json')
        dates=source['dates']
        prices=np.array(read_json(inp.PANEL)['prices'])[:,0]
        prior=read_json(parent.RUN/'ledger.json')['paths']
        family=[*parent.CASES,*CASES]
        panel={cost:[np.diff(t[k]['nav'])/t[k]['nav'][:-1] for k in parent.CASES] for cost,t in prior.items()}
        _,ds,data=tape.load(dates)
        assert ds==dates
        results={};ledger={}
        def simulate(cost,k,tag='normal',skip=None,choices=None,risk=False,full=False):
            plan=source['paths'][cost][HIGH]
            rule=Exit(k,prices,skip,choices)
            v,b=engine.replay(data,dates,np.array(plan['target']),np.array(plan['semi']),x.Z1.FEES[cost],HIGH,
                  tag='normal' if tag=='small' else tag,risk=risk,full=full,seed=10000. if tag=='small' else SEED,exit_rule=rule)
            v['triggers']=rule.events
            return v,b
        for cost in panel:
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
                        if k==HIGH:np.testing.assert_allclose(b['calendar'],prior[cost][HIGH]['calendar'],rtol=1e-10)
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
        lines=['# Z3.69 至 Z3.71 退出 v0.1.0','','|版本|成本|情景|年化|逐日回撤|共同回撤|共同Calmar|夏普|平均名义|','|---|---|---|---:|---:|---:|---:|---:|---:|']
        for tag in TAGS:
            for k in NAMES:
                for cost,t in results.items():
                    v=t[k][tag]
                    lines.append(f"|{k}|{cost}|{tag}|{v['cagr']:.2%}|{v['calendar_dd']:.2%}|{v['drawdown']:.2%}|{v['calmar']:.3f}|{v['sharpe']:.3f}|{v['gross']:.2%}|")
        save(proto,dict(results=results,pbo=pbo,audit=audit,picks=picks,walk=walk),dict(dates=dates,paths=ledger),lines)


def save(proto,out,ledger,lines,folder=RUN):
    import json
    def encode(v):return json.loads(json.dumps(v,default=lambda n:n.item(),allow_nan=False))
    atomic_write(folder/'report.md',('\n'.join(lines)+'\n').encode())
    p.jm8_v11.write_frozen(folder/'ledger.json',encode(ledger))
    p.jm8_v11.write_frozen(folder/'results.json',dict(strategy_id=proto['strategy_id'],strategy_version=proto['strategy_version'],
        protocol_sha256=x.Z1.digest(folder/'protocol.json'),artifacts_sha256={v:x.Z1.digest(folder/v) for v in ('report.md','ledger.json')},**encode(out)))


if __name__=='__main__':run()


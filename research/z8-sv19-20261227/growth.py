"""SV19–21 research adapter. SV12 short legs and external funding plans are held fixed."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
UP=D.with_name('z8-sv13-20261227')
sys.path.insert(0,str(UP))
import model as old,cap_r2 as prior
from model import *
from types import SimpleNamespace as NS
from concurrent.futures import ProcessPoolExecutor
import measure13 as mm
ROOT=R/'z8-sv19-21_20261227'
single=ROOT/'inside';combo=ROOT/'portfolio'
W=version(19,'early');F=version(20,'profit');K=version(21,'pair')
def tag(q):return version(21,q)
near=[tag(t)for t in ['wait5','wait15','trend16','trend26','small','large']]
rules={B:(0,10,21,1),K:(3,10,21,1),W:(1,10,21,1),F:(2,10,21,1),
       version(19,'lock'):(5,10,21,1),version(20,'lock'):(6,10,21,1),tag('lock'):(7,10,21,1)}
rules.update(dict(zip(near,[(3,5,21,1),(3,15,21,1),(3,10,16,1),(3,10,26,1),(3,10,21,.75),(3,10,21,1.25)])))
keys=list(rules);family=list(dict.fromkeys(keys+prior.family))
cases=['lag','lag2','delay','half','partial','stale','SOXX','SMH']
archive=prior.single;priorcombo=old.combo
def protocol():
    prev=load(archive/'protocol.json')
    refs={str(p.relative_to(R)).replace('\\','/'):hashes(p) for p in (old.single,archive,old.combo)}
    assert hashes(old.combo)=='bbb5e65cb0a4b668bb4e4f7f6346533421716aa5e7f97d1368dba2b2e5ed87a3'
    assert digest(UP/'support/trace.json')==prev['data_visibility']['baseline_trace']
    src=[D/k for k in ('growth.py','inside.py','scan.py','inventory.py','opportunities.json','inventory.json','support19.py')]+[UP/'model.py',UP/'support/trace.json',Path(a.__file__),Path(mm.__file__),Path(eng.__file__)]
    return dict(strategy_id='Z8.SV19-21',strategy_version='0.1.0',baseline=B,controls=[B,V,W,F,prior.W,prior.K],variants=rules,
      capital=1.,windows=['2017-01-03',main_day,'2025-09-05','2026-07-29','2026-12-10'],costs=prev['costs'],
      data_visibility=dict(previous='cc83df769bf65978368c8e2bb2dc4218e0a7cb97',protocols=refs,source={q.name:digest(q)for q in src},inputs=prev['data_visibility']['upstream']),
      parameters=dict(primary=K,secondary=W,family=family,neighbors=near,events=events,cases=cases,
       premise='木只将真实普通减仓后周初前的部分已满足补差需求提前。火在当前持有期净值已有盈利且行业仍向上时少做普通减持。新增增量若只来自扩大名义、少数时段或一天内信号则不成立。',
       inventory='先做SV12支持检查。当前长模块已持有，真实普通减仓后5/10/15日内双尺日涨且强于两日前、非周首新补差、短模块当日没有待减，主成本有64/80/84个信号日，按21期去重均23。火持有期权益为正且行业16/21/26期收益为正时为12/13/15日，去重7。严格双尺允许新风险下主值仅22及7日。此为机会非成交。以前历史已见。',
       settings='掩码1木2火4再要求双尺短模块均允许，后接木的有效期、火的趋势期、步长乘数。原时钟同档同工具普通调仓，排除残单、换档、退出。木要求前次普通减持实物确认后无中间加仓，首次提前min(需求10%,持有2.5%,前减25%)，首次未成只在紧邻下一日再次满足且无旧单时再试一半，原周首照常归位。火只少减min(原额10%,持有1%)，5日内不重复。木火同日有短模块减仓计划时均停止。长模块独立三账。'),
      execution='仅使用截至前一美股收盘的状态。原限价、资金费、日级、周首、未成余单、保证金和开盘170%上限不变。SV12两短模块原样，锁定SV12每日计划，开盘实际受限重算。lag和lag2仅将行业收盘输入滞后1/2期。delay仅把原已授权的额外动作推迟一日并要求当下仍有同类资格且金额不升。half对双方同档普通维护申请和新动作减半，partial/stale对首日同档维护及新动作实际回报减半或清零，保留原余单反馈。单尺只替行业信号。',
      scoring='预定联合版对SV12，木火各自与联合均做撤13段、逐年、双成本前三撤回、等名义、滞后和单尺。联合另有邻域，631后每126期按双成本低Calmar在本轮族扩展或滚动504期选版。独立和三仓累计族分列，PBO6/8最差不超20%，DSR至少95%，126/252首尾至少60%，集中度30/60%，邻域70%。先查生存、保护、恢复与持盈，再看双成本净年化及Calmar、等名义、去最强和延迟，缺独立前瞻不晋升。无交易。')
@lru_cache(None)
def auxiliary(cost,mode):
    ds,px=parent.mod_source()
    if mode in ('SOXX','SMH'):px=px[:,[int(mode=='SMH')]*2]
    ix={d:i for i,d in enumerate(ds)}
    trace=load(UP/'support/trace.json')
    block={q['d']for q in trace if q['c']==cost and q['new']<0}
    allow=set.intersection(*[{q['d']for q in trace if q['c']==cost and q['g']==symbol and q['allowed']and q['new']>=0}for symbol in ('SOXX','SMH')])
    return ix,px,px.mean(1),block,allow
@lru_cache(None)
def fixed(cost):
    base=Candidate(cost,B,'normal',None)
    src,_,_=base.build()(a.bundle,a.inputs[cost])
    with np.load(old.single/'parts'/(cost+'_earthMetal_normal.npz')) as z:
        np.testing.assert_allclose(z['x'][:,0],[x['nav']for x in src[0]['ledger']][-len(z['x']):],rtol=1.e-11)
    return src[4]

class LongChange(Candidate):
    def __init__(self,c,k,case,schedule):
        super().__init__(c,B,'normal',None)
        self.which=k;self.test=case;self.changes=schedule or {};self.recent=False
        self.lines=[];self.actual=[];self.clock=[]
    def long(self,bundle):
        ordinary=eng.planned_retry(bundle)
        ix,px,sector,block,allow=auxiliary(self.c,self.test if self.test in ('SOXX','SMH')else 'both')
        state={}
        def decide(day,d,cash,qty,asset,last,targets,market,execution,fee,residual):
            self.recent=False
            args=(day,d,cash,qty,asset,last,targets,market,execution,fee,residual)
            req=ordinary(*args)
            if not d:return req
            key=self.changes.get(d,self.which) if d>=main_day else B
            bits,life,n,scale=rules[key]
            s=state.setdefault(id(targets),dict(id=len(state),ptr=targets,prev=None,anchor=1.,lastfire=-100,credit=None))
            prev=s['prev']
            t=ix.get(d,-1000)
            if not prev or prev[0]!=asset or not qty:
                s.update(anchor=prev[2]if prev else 1.,credit=None,lastfire=-100)
            elif prev[3]=='trim'and abs(qty)<abs(prev[1])-1e-12:
                s['credit']=dict(t=t,units=abs(prev[1])-abs(qty),attempt=0)
            elif abs(qty)>abs(prev[1])+1e-12:s['credit']=None
            due=s.pop('later',None)
            s['prev']=(asset,qty,last['nav'],'none')
            if d<main_day:return req
            full=req or eng.v5.limit.long_leg.retry(*args)
            if not eligible(full,qty,asset,residual,d,targets,bundle):return req
            amount=full[1]
            role='trim'if amount*qty<0 else ('add' if req else 'defer')
            s['prev']=(asset,qty,last['nav'],role)
            self.recent=bool(req)
            j=t-{'lag':1,'lag2':2}.get(self.test,0)
            assert j>n
            ready=d not in block and (not bits&4 or d in allow)
            gain=last['nav']/s['anchor']-1
            trigger=None;change=0.;repeat=0;age=None;credit=0.
            if role=='defer' and bits&1 and s['credit']:
                m=s['credit'];age=t-m['t'];credit=m['units']
                ok=bool((px[j]>px[j-1]).all()and sector[j]>sector[j-2])
                repeat=m['attempt']
                if ready and age<life and ok and (not repeat or (repeat==1 and t==m['sent']+1)):
                    trigger='wood'
                    change=min(.10*scale*abs(amount),.025*scale*abs(qty),.25*credit)*(.5 if repeat else 1.)
            if role=='trim' and bits&2 and ready and gain>0 and sector[j]>sector[j-n] and t-s['lastfire']>5:
                trigger='fire'
                change=min(.10*scale*abs(amount),.01*scale*abs(qty))
            if self.test=='delay' and trigger:
                s['later']=(key,trigger,change,t)
                if not due or due[0:2]!=(key,trigger) or due[3]!=t-1:change=0.
                else:change=min(change,due[2])
            if trigger and change>1.e-12:
                if trigger=='wood':
                    assert not req and abs(amount)<=abs(qty) and change<=.25*credit+1e-12
                    out=math.copysign(change,amount);m['attempt']+=1;m['sent']=t
                else:
                    assert req and change<abs(amount)
                    out=math.copysign(abs(amount)-change,amount)
                    s['lastfire']=t
                assert out*amount>0 and abs(out)<abs(amount)
                self.recent=True
                req=full[0],out,full[2],full[3]
                line=dict(signal=d,day=day,role=trigger,asset=asset,leg=s['id'],side=role,repeat=repeat,
                          withheld=change/abs(qty),original=amount,adjusted=out,age=age,credit=credit,gain=gain,
                          trend=sector[j]-sector[j-n],strict=int(d in allow),prior_qty=qty)
                self.lines.append(line);self.audit.append(line)
            if req and self.test=='half':req=req[0],req[1]*.5,req[2],req[3]
            return req
        return decide
    def build(self):
        play=super().build()
        v5=play.__globals__['v5'];leg=v5.limit.long_leg
        withg=eng.frequency.with_globals
        class Feed:
            def __init__(self,base,mult):self.base=base;self.mult=mult
            def __getattr__(self,n):return getattr(self.base,n)
            def slices(self,*args,**kw):
                raw=self.base.slices(*args,**kw)
                return dict(raw,fills=[dict(f,signed_quantity=f['signed_quantity']*self.mult) for f in raw['fills']] if self.mult else [])
        def transact(symbol,day,signal,wanted,cash,qty,events,execution,fee,exact):
            if self.recent and self.test in ('partial','stale'):execution=Feed(execution,.5 if self.test=='partial'else 0.)
            result=leg.transact(symbol,day,signal,wanted,cash,qty,events,execution,fee,exact)
            if self.lines and self.lines[-1]['day']==day and 'fill'not in self.lines[-1]:
                rec=result[-1];self.lines[-1].update(fill=rec['filled_quantity'],status=rec['status'],request=rec['signed_quantity'])
            return result
        inject=play.__globals__['local_variant']
        def custom(fn,token,target,more):
            if fn is leg.sleeve:more=dict(more,transact=transact)
            return inject(fn,token,target,more)
        modified=withg(play,local_variant=custom)
        def bound(bundle,inputs):
            out,red,ov=modified(bundle,inputs)
            y,ref,market,orders,plans,short,long=out
            base=fixed(self.c)
            assert all('fill'in q for q in self.lines)
            mismatch=[(d,g,base[d])for d,g in plans.items()if g!=base[d]]
            self.clock=mismatch
            terms=eng.v5.v4.PARAMETERS['costs'][self.c]
            if mismatch:
                y=eng.frequency.outer_path(eng.RULE)(bundle['sample'],market,base,gross_cap=1.7,
                   trade_fee=terms['external_trade_fee'],borrow_rate=terms['external_borrow'])
            return (y,ref,market,orders,base,short,long),red,ov
        return bound

"""SV23 shared early and weekly quantity. All account state is local to this offline replay."""
from pathlib import Path
import sys
HOME=Path(__file__).resolve().parent
LAST=HOME.with_name('z8-sv19-20261227')
sys.path.insert(0,str(LAST))
import growth as g,room as r22,inside as engine
from growth import *
from datetime import date
from tools.market.jm8_v11 import write_frozen

ROOT=R/'z8-sv23_20261227'
single=ROOT/'inside';combo=ROOT/'portfolio'
def tag(t):return version(23,t)
K=tag('shared');A=tag('room');L=tag('local');T=tag('late');S=tag('strict')
near=[tag(n)for n in ('small','large','days5','days15')]
rules={B:(0,10,1),K:(1,10,1),A:(2,10,1),L:(3,10,1),T:(4,10,1),S:(5,10,1),
       near[0]:(1,10,.75),near[1]:(1,10,1.25),near[2]:(1,5,1),near[3]:(1,15,1)}
keys=list(rules)
family=list(dict.fromkeys(keys+r22.family))
mains=[K,A,L,T]
cases=['lag','lag2','delay','half','partial','stale','SOXX','SMH']
def protocol():
    refs={q.name:hashes(q)for q in [g.single,g.combo,r22.single,r22.combo]}
    assert refs['portfolio']=='e85315c6831abbf8df4cb2f436167e30314a72f86650589bcbeb2c23334c42dc'
    assert refs['reserve-portfolio']=='17025023f7bd2c43138bac2d7b98b8b702acdd5c6407e32c3b007c69a4192465'
    prev=load(g.single/'protocol.json')
    assert digest(g.UP/'support/trace.json')==prev['data_visibility']['source']['trace.json']
    src=[Path(__file__),HOME/'trial23.py',HOME/'support.py',Path(g.__file__),Path(engine.__file__),Path(mm.__file__),Path(a.__file__),Path(eng.__file__),LAST/'orders.csv']
    return dict(strategy_id='Z8.SV23',strategy_version='0.1.0',baseline=B,variants=rules,controls=[B,V,g.W,r22.K],capital=1.,windows=prev['windows'],costs=prev['costs'],
       data_visibility=dict(previous='3266ae53708526bc00043d3b444834726ae56312',parents=refs,source={q.name:digest(q)for q in src},upstream=prev['data_visibility']['inputs']),
       parameters=dict(primary=K,secondary=A,sequence=mains,family=family,neighbors=near,cases=cases,events=events,
           premise='提前量改变了周首补差门槛。试验分离原本合格的周首权利与剩余数量，只扣已确认的同模块提前成交。若补回原申请后仍难提升双成本三仓长期净复利，保留SV12。检验没有原周首授权的提前风险及负段集中。',
           support='SV19正常主压已成交52/53笔，末笔不完整。余下51/52笔中周首合格30/30笔，原申请消失各4笔3日。距离1/2/3个交易日内分别覆盖14/23/43笔主成本，去重间隔21期约9/13/16组。按实际执行日周四及以后各22笔，原资格12笔。少数三日不能作为独立样本。',
           methods='代码1同一日SV12独立账本的同档同工具合格原单按本模块权益比例换算，减去本周已成提前量，与当下可行缺口取小。2在1上加SV22当日超容差余量一半限制。3不依赖影子，按实仓扣除提前量重算当地容差资格。4在1上仅周四或周五执行提前单。5在1上要求原两短模块均允许新增风险。其余为有效日数和步长因子。木按原SV19真实减仓后、双尺同涨且超过两日前、同档非周首的允许量10%、股数2.5%、前减25%三者取小，首次未成后仅紧邻次日再次满足才半量。沿用SV12外层计划、火土金水原状。'),
       execution='收盘完成才决策，后续窗口按旧时钟限价和资金费模拟。每腿每工具独立，未成不扣，部分只扣实成并优先处理原余量。未到周首不借未来指令，周首无需求不补，遇换档、换标、减仓和状态撤回取消衔接。原保护不延迟。lag/lag2只移动新增行业判据，delay推迟额外试单一日且须仍有同类许可。half普通申请减半并按半量原授权扣实成，partial/stale普通维护和新动作首窗成交减半或零。SOXX/SMH替换行业观察尺。对照同情景。不得自动晋升或委托。',
       scoring='主版SV23-shared对SV12，另对原J01、SV19、SV22。四个机制单列双成本、延迟、单尺、部分成交和13组撤回，主版另验逐年与独立仓前三跨成本撤回、邻域、631期后扩展/504期滚动重选。累计族按历史两成本较低Calmar，6/8块PBO最差≤20%，DSR≥95%，126/252非重叠首尾≥60%，邻域≥70%，最大及前三正段≤30%及60%。要求成本后年化、Calmar、等名义、执行延迟、撤最大段均改善，优先检查生存、周首资格、真实成交和恢复。历史已见，当前前瞻0。')

@lru_cache(None)
def reference(cost,shock):
    """Contemporaneous SV12 only. No fills or returns from the next session enter the decision."""
    out={};ids={}
    class Ref(LongChange):
        def long(self,bundle):
            initial=super().long(bundle)
            def run(day,d,cash,qty,asset,last,targets,market,execution,fee,residual):
                if id(targets)not in ids:ids[id(targets)]=(len(ids),targets)
                req=initial(day,d,cash,qty,asset,last,targets,market,execution,fee,residual)
                if d and d>=main_day:
                    ok=bool(req and qty*req[1]>0 and eligible(req,qty,asset,residual,d,targets,bundle))
                    out[ids[id(targets)][0],d]=(asset,last['nav'],abs(req[1])if ok else 0.)
                return req
            return run
    obj=Ref(cost,B,shock,None)
    res,_,_=obj.build()(a.bundle,a.inputs[cost])
    with np.load(g.single/'parts'/(cost+'_Z8.SV12-earthMetal_'+shock+'.npz'))as z:
        np.testing.assert_allclose(z['x'][:,0],[x['nav']for x in res[0]['ledger']][-len(z['x']):],rtol=1.e-11)
    return out

class Shared(LongChange):
    def __init__(self,*args):
        super().__init__(*args)
        self.links=[]
    def long(self,bundle):
        case=self.test
        shock=case if case in ('partial','stale','half')else 'normal'
        ref=reference(self.c,shock)
        ordinary=eng.planned_retry(bundle)
        openings,_=eng.frequency.clocks([*bundle['sample'],bundle['v6_next_session']])
        weekly=openings[eng.RULE.ordinary_clock]
        ix,px,sector,block,allow=auxiliary(self.c,case if case in ('SOXX','SMH')else 'both')
        state={}
        def decide(day,d,cash,qty,asset,last,targets,market,execution,fee,residual):
            self.recent=False
            args=(day,d,cash,qty,asset,last,targets,market,execution,fee,residual)
            order=ordinary(*args)
            if not d:return order
            s=state.setdefault(id(targets),dict(leg=len(state),ptr=targets,prev=None,clip=None,ticket=None))
            k=self.changes.get(d,self.which) if d>=main_day else B
            mode,life,size=rules[k]
            t=ix.get(d,-999)
            prev=s['prev'];due=s.pop('due',None)
            if not prev or prev[0]!=asset or not qty:s['clip']=None
            elif prev[2]=='trim'and abs(qty)<abs(prev[1])-1e-12:
                s['clip']=dict(t=t,units=abs(prev[1])-abs(qty),attempt=0)
            elif abs(qty)>abs(prev[1])+1.e-12:s['clip']=None
            s['prev']=(asset,qty,'none')
            if d<main_day:return order
            active=s['ticket'];leg=s['leg'];first=day in weekly
            before=bundle['previous'].get(d)
            kind,target,weight,tol=targets[d]
            same=bool(qty and asset in ('SOXS','SOXL')and target==asset and before in targets and targets[d][:3]==targets[before][:3])
            asset0,nav0,plan=ref[leg,d]
            plan=plan*last['nav']/nav0 if asset0==asset else 0.
            denom=abs(qty)
            mark=last['close_mark']
            direction=1 if qty>0 else -1
            gap=max(0.,direction*(last['nav']*weight/mark-qty))if same else 0.
            threshold=tol*last['nav']/mark if same else 0.
            allowed=d not in block and (mode!=5 or d in allow)
            regular=bool(order and eligible(order,qty,asset,residual,d,targets,bundle))
            self.recent=regular
            if regular and order[1]*qty<0:s['prev']=(asset,qty,'trim')
            if regular and case=='half':order=(order[0],order[1]*.5,order[2],order[3])
            native=abs(order[1])if regular and order[1]*qty>0 else 0.
            def entry(role,units,trigger,paid,cap,initial,source,why,attempt=0):
                line=dict(signal=d,day=day,leg=leg,role=role,asset=asset or '',episode=source,reason=why,prior_qty=qty,
                          weekly=int(first),pending=int(bool(residual)),gap=gap,threshold=threshold,shadow=plan,
                          original=native,paid=paid,budget=cap,adjusted=units,withheld=abs(units-native)/(denom or 1),
                          credit=initial,repeat=attempt,allowed=int(allowed),fresh=int(trigger))
                if units>1.e-12:
                    self.lines.append(line)
                else:line.update(request=0.,fill=0.,status='NONE')
                self.links.append(line)
                return line
            def grant(units):
                return (asset,direction*units,kind,False) if units>1.e-12 else None
            if active:
                last_order=active['record']
                if last_order is not None:
                    actual=abs(last_order['fill'])
                    assert actual<=last_order['adjusted']+1.e-11
                    active['paid']+=actual
                    assert active['paid']<=active['limit']+1.e-11
                    active['record']=None
                paid=active['paid'];start=active['start'];initial=active['initial']
                # Never let a stale split survive a change in instrument, state or priority.
                if not same or asset!=active['asset'] or active['key']!=k or (order and order[1]*qty<0):
                    entry('stop',0.,False,paid,0.,initial,start,'risk_or_change')
                    s['ticket']=None
                    return order
                if residual:
                    # An outstanding order owns the only available slot. No additional weekly order.
                    left=max(0.,active['limit']-paid)
                    amount=min(abs(residual[1]),left,gap,abs(order[1])) if order and order[1]*qty>0 and residual[0]==asset and residual[1]*qty>0 else 0.
                    if d in block:amount=0.
                    row=entry('residual',amount,False,paid,active['limit'],initial,start,'prior_first')
                    active['record']=row
                    if first:active['weekly']=True
                    if amount<=1.e-12:s['ticket']=None
                    return grant(amount)
                if active['weekly'] or paid<=1.e-12:
                    s['ticket']=None
                elif first:
                    full=gap+paid
                    cap=plan if mode!=3 else (full*(.5 if case=='half' else 1.)if full>=threshold else 0.)
                    left=max(0.,cap-paid)
                    amount=min(gap,left)
                    if not allowed:amount=min(native,amount)
                    if amount>1.e-12:
                        free=last['nav']-denom*mark if asset=='SOXS'else cash
                        price=execution.limit_price(asset,direction*amount,d,day)
                        amount=min(amount,max(0.,free)/(price*(1+fee)))
                    assert amount<=left+1.e-12 and amount<=gap+1.e-12
                    why=('no_plan'if cap<=1e-12 else 'covered'if left<=1e-12 else 'blocked'if not allowed and not native else 'reopen'if not native and amount>1.e-12 else 'net')
                    row=entry('weekly',amount,True,paid,cap,initial,start,why)
                    active.update(weekly=True,record=row,limit=paid+amount)
                    self.recent=True
                    if amount<=1.e-12:s['ticket']=None
                    return grant(amount)
                elif d in block:
                    entry('stop',0.,False,paid,0.,initial,start,'risk')
                    s['ticket']=None
                    return order
                else:
                    assert not order or order[1]*qty<=0
                    return order
            if order or residual or not mode or first or not s['clip'] or not same or not allowed:return order
            full=eng.v5.limit.long_leg.retry(*args)
            if not eligible(full,qty,asset,residual,d,targets,bundle)or full[1]*qty<=0:return order
            m=s['clip'];age=t-m['t'];repeat=m['attempt']
            j=t-{'lag':1,'lag2':2}.get(case,0)
            if mode==4 and date.fromisoformat(day).weekday()<3:return order
            if age>=life or not (px[j]>px[j-1]).all() or sector[j]<=sector[j-2]:return order
            if repeat and (repeat!=1 or t!=m['sent']+1):return order
            units=min(.10*size*abs(full[1]),.025*size*denom,.25*m['units'])*(.5 if repeat else 1.)
            if mode==2:units=min(units,.5*max(0.,gap-threshold))
            if case=='delay':
                s['due']=(k,t,units)
                if not due or due[:2]!=(k,t-1):return order
                units=min(units,due[2])
            if case=='half':units*=.5
            if units<=1.e-12:return order
            assert 0<units<=gap+1e-12 and units<=m['units']*.25+1e-12
            m.update(attempt=repeat+1,sent=t)
            row=entry('pilot',units,True,0.,units,m['units'],d,'advance',repeat)
            s['ticket']=dict(key=k,asset=asset,paid=0.,initial=m['units'],record=row,limit=units,start=d,weekly=False)
            self.recent=True
            return grant(units)
        return decide

"""SV13-17. Daily restoration, profit participation and trigger persistence over SV12."""
from pathlib import Path
import sys, json, math, inspect, os, io, time, hashlib
import numpy as np
from collections import defaultdict,Counter
from functools import lru_cache
H=Path(__file__).resolve().parent
PRE=H.with_name('z8-sv07-20261227')
sys.path.insert(0,str(PRE))
import focus as parent
from focus import a,eng,mod,eligible,main_day,first,V,gate,save,digest,hashes,load,freeze,finish,npstore,costs,write_frozen
import measure_sv as meas
R=parent.R; ROOT=R/'z8-sv13-17_20261227'
single=ROOT/'single';combo=ROOT/'combo'
B=parent.K;J=parent.paired(B);events=parent.events
def version(n,name):return f'Z8.SV{n}-{name}@0.1.0'
def paired(k):return parent.paired(k)
W=version(13,'restore');F=version(14,'keep');WF=version(15,'both')
S=version(16,'smooth');C=version(16,'cap');SC=version(16,'steady')
K=version(17,'blend')
near=[version(17,t) for t in ('days3','days8','votes2','votes4','small','large')]
# W,F, soft trigger, suppress doubling; lifetime; voting lookback; fraction of prior reduction
rules={B:(0,5,1,.25),K:(15,5,3,.25),W:(1,5,1,.25),F:(2,5,1,.25),WF:(3,5,1,.25),
       S:(4,5,3,.25),C:(8,5,1,.25),SC:(12,5,3,.25),
       version(17,'noW'):(14,5,3,.25),version(17,'noF'):(13,5,3,.25),
       version(17,'noS'):(11,5,1,.25),version(17,'noC'):(7,5,3,.25)}
rules.update(dict(zip(near,[(15,3,3,.25),(15,8,3,.25),(15,5,2,.25),(15,5,4,.25),(15,5,3,.15),(15,5,3,.35)])))
keys=list(rules);family=keys+parent.keys
def protocol():
    prev=parent.protocol()
    proof={p.name:hashes(p)for p in [parent.single,parent.parent.single,parent.parent.combo]}
    assert proof['focus']=='da97fc2a1842b06af619613991eca7818af0ab6ff4e14598aff65eccd25c0f88'
    names=[H/'probe.py',H/'model.py',H/'run.py',PRE/'focus.py',Path(a.__file__),Path(mod.__file__)]
    return dict(strategy_id='Z8.SV13-17',strategy_version='0.1.0',baseline=B,controls=[B,V,W,F,WF,S,C,SC],variants=rules,
        capital=1.,windows=['2017-01-03',first,main_day,'2025-09-05','2026-12-10'],costs=prev['costs'],
        data_visibility=dict(code={q.name:digest(q)for q in names},prior=proof,source='2fa815320a1f02e9048aaba9bfaf8e4ea2a75071',upstream=prev['data_visibility']['cache'],baseline_trace=digest(H/'support/trace.json')),
        parameters=dict(primary=K,secondary=WF,family=family,neighbors=near,events=events,
         premise='SV12的土金修正可能在回撤后或趋势延续时占用过多机会。木只对实际完成的额外保护分步恢复，火只收窄高方向补空的折扣。多收盘投票与不重复加倍分别检验时点和集中度。若恢复滞后、正贡献日损失、撤回或延迟不改善则否定。',
         support='上轮已见。SV12两成本土27/金32个改量日。5期内原允许且无待单、两尺同涨并超过两日前行业收盘，土对应12个原成交日、金仅1日。3/8期为12+1、12+2。火的2/3/4日双强各13个改量日。极端稀疏，只恢复确认差量的一部分，既有活动保护优先。',
         methods='沿用SV12影子方向、原土金资格。位1木，2火，4多日确认，8免重复加倍。限额记忆仅来自紧邻上一笔修正完整成交，不计未成、新指令或重叠旧仓。已有常规单优先。无待单、原收盘许可且未触发风险，双尺涨且行业高于两日前，首次补回25%，第二次须连续确认，累计最多两次；各自还受持有量1%与本腿1倍名义余量。退出后需原信号，不造第三次机会。火在双尺连续3日高于21均线、5/21上行占优且当日上涨时少扣25%土修正。稳定化用当前及前2期原条件占比缩放本次额外行动，仅在原新REFILL及部分WEATHER_COVER处生效。免加倍时连续信号也不超过首步。'),
        execution='按已完成共同日决策。原V7四模块和成交、周首规则、费用、借款、开盘170%约束不变。只改新授权数量与新增撤销权，木订单一天有效，不滚存未成交。half将补空和新增木原申请量减半，partial与stale对首个执行窗口的REFILL、天气回补和木恢复实际模拟成交量减半或归零，余量走原反馈，木余量到期；两边同时重放。延迟新干预以同类当日许可为前提。原生窗另计，小时分钟不产生信号。',
        scoring='SV17-blend固定主版，主版对SV12单独13段、逐年和前三撤回；对V7另算归档累计族、前三撤回与SV12最大段撤回。候选择版仅限本轮族以免回选无关旧机制。，SV15-both为无稳定化对照。与SV12比净复利、Calmar、最大回撤、恢复及持盈。另与V7比13组集中度、撤回和执行敏感性，不能靠缩小作用量冒充改善。历史族6/8块PBO与DSR，126/252首尾，邻域、逐组/年度和前三撤回、额外一日、等名义、631起扩展及504滚动，保留不足。独立前瞻0，禁止自动晋升。')
@lru_cache(None)
def state_inputs(gauge):
    ds,px=parent.mod_source()
    if gauge!='both':px=px[:,[int(gauge=='SMH')]*2]
    start=a.ids[ds[0]];g=px.mean(1);f=parent.indicators(21,5,gauge)
    state={}
    for j,d in enumerate(ds):
        if d not in f:continue
        u,v,strong,weak,_=f[d]
        hold=all(f.get(q,(0,0,False))[2] for q in ds[j-2:j+1])and u>0 and v>0 and g[j]>g[j-1]
        restore=(px[j]>px[j-1]).all() and g[j]>g[j-2]
        state[start+j]=(bool(restore),bool(hold),bool(weak and v<0.))
    return state

class Candidate(parent.Intervention):
    def __init__(self,*args):
        super().__init__(*args)
        self.banks={};self.last={}
    def short(self,gauge,day,shares,nav,close,previous,pending,actual,permitted=True):
        if gauge not in eng.v5.GAUGES or day not in a.ids or day<(first if self.case=='early' else main_day):
            if actual:self.wait[gauge]=actual<0
            return pending
        t=a.ids[day]
        key=self.route.get(day,self.k)
        k=key if key in rules else B
        if key not in rules:
            self.banks.pop(gauge,None);self.last.pop(gauge,None)
            return super().short(gauge,day,shares,nav,close,previous,pending,actual)
        mask,life,votes,frac=rules[k]
        if self.case=='early'and day>=main_day:mask=0
        view=t-({'lag':1,'lag2':2}.get(self.case,0))
        if self.case=='lagwood':view=t-1
        gauge_mode={'SOXX':'SOXX','SMH':'SMH'}.get(self.case,'both')
        flags=state_inputs(gauge_mode)
        rising,hold,alert=flags.get(view,(False,False,False))
        last=self.last.pop(gauge,None)
        if actual:
            self.wait[gauge]=actual<0
            if last and last['kind']=='wood':
                x=self.banks.get(gauge)
                if x:
                    x['left']=max(0.,x['left']-max(0.,actual));x['n']+=1;x['filled']=t
            else:
                self.banks.pop(gauge,None)
                if last and last['key']==k and last['credit']>0 and abs(actual/last['request']-1.)<=1.e-10:
                    self.banks[gauge]=dict(left=last['credit'],total=last['credit'],origin=last['kind'],start=t,n=0,filled=-1,key=k)
        if last and last['kind']=='wood'and not actual:self.banks.pop(gauge,None)
        if pending or not shares or not previous:self.banks.pop(gauge,None)
        x=self.banks.get(gauge)
        if x and (not(mask&1)or x['key']!=k or t-x['start']>=life or x['n']>=2 or (x['n'] and x['filled']!=t)):
            self.banks.pop(gauge,None);x=None
        if x and permitted and rising and nav>shares*close and t<len(a.history)-1:
            # The signal is formed after the close, only on original new-risk permission.
            # No order can exceed the unused part of the previously confirmed difference.
            second=x['n']>0
            if second and not flags.get(view-1,(False,))[0]:return pending
            delta=min(x['left'],frac*x['total'],shares*.01,max(0.,nav/close-shares))
            if self.case=='delay' and not flags.get(view-1,(False,))[0]:return pending
            if self.case=='half':delta*=.5
            if delta>1e-12:
                assert not pending and 0<delta<=x['left'] and (delta+shares)*close<=nav+1.e-7
                self.last[gauge]=dict(kind='wood',request=delta,key=k)
                self.audit.append(dict(role='wood',signal=day,day=a.history[t+1],asset='SOXS',leg=gauge,
                    side='restore',repeat=int(second),withheld=delta/shares,original=0.,adjusted=delta,origin=x['origin'],
                    authorization=x['total'],age=t-x['start'],permitted=1))
                return dict(quantity=delta,reason='SV_REPAIR',signal_date=day,signal_close=close)
        if pending is None or not shares or not previous or pending.get('first_signal',pending['signal_date'])!=day:return pending
        amount=pending['quantity']
        if pending['reason']=='REFILL'and amount>0:role=0 if self.wait[gauge] else 2
        elif pending['reason']=='WEATHER_COVER'and -shares*(1.-1e-10)<amount<0:role=3
        else:return pending
        def pressure(pos):
            if role==0:return 0.
            if role==2:return float(parent.raw[self.c][pos]>2.5)
            return float(flags.get(pos,(0,0,False))[2])
        i=t if self.case=='lagwood'else view
        vote=np.mean([pressure(i-j)for j in range(votes if mask&4 else 1)])
        old=self.prior.get((gauge,role))
        repeat=bool(old and old[0]>=t-5 and old[1]==k and old[2]>0)
        rate=2. if repeat and not mask&8 else 1.
        change=min(.1*abs(amount),.025*shares)*rate*vote
        raw=change
        if mask&2 and role==2 and hold:change*=1-frac
        if self.case=='delay':
            change=min(old[2],abs(amount)*.5,shares*.05) if repeat and old[0]==t-1 else 0.
        self.prior[gauge,role]=(t,k,raw*(1-frac if mask&2 and role==2 and hold else 1))
        if role==3:change=min(change,max(0.,shares-abs(amount)))
        new=math.copysign(abs(amount)+(change if role==3 else -change),amount)
        if self.case=='half' and role!=3:new*=.5
        assert amount*new>0 and (role!=3 or -shares-1.e-9<=new<=amount)
        if change>0:
            self.last[gauge]=dict(kind='earth'if role==2 else 'metal',request=new,credit=change*(.5 if self.case=='half'and role==2 else 1.),key=k)
            self.audit.append(dict(signal=day,day=a.history[t+1]if t+1<len(a.history)else '',role='earth'if role==2 else 'metal',
                asset='SOXS',leg=gauge,side='add'if role==2 else 'trim',repeat=int(repeat),withheld=change/shares,original=amount,adjusted=new,
                vote=vote,fire=int(bool(mask&2 and role==2 and hold)),retained=(raw-change)/shares,direction=parent.raw[self.c][i]))
        return dict(pending,quantity=new)
    def long(self,bundle):
        return eng.planned_retry(bundle)
    def build(self):
        part=eng.v5.limit.short_leg;withg=eng.frequency.with_globals
        def inject(fn,source,body,extra):
            token_fill='            cost = 0.\n            for row in fills:'
            if self.case in ('stale','partial'):
                assert body.count(token_fill)==1
                body=body.replace(token_fill,"""            if pending.get('first_signal',signal)==signal and pending['reason'] in ('REFILL','WEATHER_COVER','SV_REPAIR') and day>='2021-10-07':
                if fill_mode=='stale':fills=[]
                else:fills=[dict(q,signed_quantity=.5*q['signed_quantity']) for q in fills]
"""+token_fill)
            trigger='        rows.append(dict(date=day, nav=nav, before_open=before_open'
            token='        pending = outstanding'
            assert body.count(trigger)==body.count(token)==1
            body=body.replace(token,"        if outstanding and outstanding['reason']=='SV_REPAIR':outstanding=None\n"+token)
            body=body.replace(trigger,"""        if day>=trade_start:
            live = inspect.getclosurevars(risk_control).nonlocals['status'][day]
            clear = live['close_new_allowed' if 'close_new_allowed' in live else 'new_allowed'] and not live['weather'] and not live['trend'] and not live['ml'] and relative[day]['base_restore_allowed']
            pending = change(gauge,day,shares,nav,close,previous,pending,actual,clear)
            if pending and pending['reason']=='SV_REPAIR':live['deploy']=True
"""+trigger)
            return part.local_variant(fn,source,body,dict(extra,change=self.short,fill_mode=self.case))
        account=withg(part.partial_account,local_variant=inject)()
        short=withg(part.short_replay,short_account=account)
        from types import SimpleNamespace as NS
        limit=NS(**(vars(eng.v5.limit)|dict(short_leg=NS(short_replay=short))))
        return withg(eng.replay,v5=NS(**(vars(eng.v5)|dict(limit=limit))),planned_retry=self.long)


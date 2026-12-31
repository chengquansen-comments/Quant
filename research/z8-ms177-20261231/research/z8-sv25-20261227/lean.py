"""SV25–27. Pure rule reduction and local adapters for the existing research engine."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
OLD=HERE.with_name('z8-sv24-20261227')
sys.path[:0]=[str(HERE.with_name('z8-sv13-20261227')),str(HERE.with_name('z8-sv19-20261227'))]
from model import *
from types import SimpleNamespace as NS
from concurrent.futures import ProcessPoolExecutor
import measure13 as mm
ROOT=R/'z8-sv25_20261227';single=ROOT/'inside';combo=ROOT/'portfolio'
old=R/'z8-sv24_20261227'
prior=old/'portfolio'
E=version(25,'exactV7');D=version(25,'exact12')
K=version(26,'local');A=version(26,'fast');T=version(26,'plain');F=version(26,'earth')
def tag(t):return version(26,t)
def collapse(t):return version(27,t)
near=[tag(n) for n in ('q70','q80','small','large')]
def spec(earth='local',metal='both',limit=.75,size=1.,repeat=True,sh=None,lg=None,outer='all'):
    return dict(earth=earth,metal=metal,threshold=limit,scale=size,repeat=repeat,short=sh,long=lg,outer=outer)
rules={B:spec('shadow'),V:spec('off','off'),E:spec('off','off'),D:spec('shadow'),K:spec(),A:spec(metal='fast'),
       T:spec('all','all'),F:spec(metal='off'),tag('uncapped'):spec('all'),tag('once'):spec(repeat=False),
       tag('weather'):spec(metal='all'),tag('bare'):spec('all','all',repeat=False),
       near[0]:spec(limit=.7),near[1]:spec(limit=.8),near[2]:spec(size=.75),near[3]:spec(size=1.25)}
for q in ('SOXX','SMH'):
    rules[collapse('short'+q)]=spec('off','off',sh=q)
    rules[collapse('long'+q)]=spec('off','off',lg=q)
    rules[collapse('only'+q)]=spec('off','off',sh=q,lg=q)
for q in ('noAttack','noReversal','noExtension','noCut','flat','daily'):
    rules[collapse(q)]=spec('off','off',outer=q)
rules[collapse('lean')]=spec(metal='fast',outer='noExtension')
rules[collapse('three')]=spec(sh='SOXX')
rules[collapse('two')]=spec(sh='SOXX',lg='SOXX')
keys=[B,K,A,F,T]+[k for k in rules if k not in (V,B,D,E,K,A,F,T)]
archive=load(old/'inside/protocol.json')['parameters']['family']
family=list(dict.fromkeys(keys+archive))
mains=[K,A,T]
cases=['lag','lag2','delay','half','partial','stale','SOXX','SMH']
def protocol():
    refs={q.name:hashes(q)for q in (old/'inside',prior,mod.root)}
    present=load(old/'inside/protocol.json')
    src=[Path(__file__),HERE/'trial25.py',HERE/'support.py',Path(parent.__file__),Path(a.__file__),Path(eng.__file__),Path(eng.original.__file__),
         Path(eng.v5.__file__),Path(eng.v5.limit.short_leg.__file__),Path(eng.v5.limit.long_leg.__file__),
         HERE.with_name('z8-sv13-20261227')/'support/trace.json']
    return dict(strategy_id='Z8.SV25-27',strategy_version='0.1.0',baseline=B,controls=[B,V,D,E,parent.singles[2],parent.singles[3]],variants=rules,
        capital=1.,costs=present['costs'],windows=['2017-01-03',first,main_day,'2025-09-05','2026-07-29','2026-12-10'],
        data_visibility=dict(previous='ba2e89d19edb1144a6e1747ec69c2c369a8ea20b',parents=refs,source={q.name:digest(q)for q in src},cache=digest(mod.cache/'receipt.json')),
        parameters=dict(primary=K,secondary=A,sequence=mains,neighbors=near,events=events,cases=cases,family=family,
         premise='删去不进入分配的XSD账户回放及未选V4资金方案，要求逐日严格等价。另尝试去掉SV12土修正的并行V7影子，改用本腿占用。测试金的简化及删除、单尺替代、外层删档。原风险退出和硬上限优先。结构简化须在独立和组合均保住净增长及最大回撤。',
         support='V7两短模块同工具，主窗25日申请原因不同。长模块209日工具不同。主压SOXX普通补空78日，按21期去重24。按本腿已用名义0.70/0.75/0.80以上分别59/48/32日，去重22/21/16。原土信号27日。2倍档只有13个收盘、3组，不据此调整阈值。支持计数为旧已见样本。',
         timing='原V7及等价版从2017年初始化。SV12及本腿修正从2021-10-06启动，原四腿时钟不动。SV27合并路径从初始化即单尺运行，固定60/40两组并等分至原槽位，只比较同窗增长倍数，不模拟中途换仓。外层删档和频率消融从共同主窗决策开始。'),
        execution='仅收盘决策，次执行窗用原限价、资金费、借款、周首和170%开盘约束。partial与stale对新增补空及天气回补的首窗成交减半或清零，half对新增补空申请减半。lag/lag2让判断输入滞后1/2日，delay延后一日且当日仍须原单许可。SOXX/SMH只替换金的判断输入。试验不改实盘。',
        scoring='优先V7和SV12逐日等价，候选对SV12及正式V7分别比较。严格守住为主压独立和三仓全窗相对终值不低于0、最大回撤不加深，浮点容差1e-9。另列近似范围终值至少99%、回撤增幅不超过0.25个百分点，不能当作通过。SV26-local为唯一主版，其他结构不得按收益替换。三个简化版做13段撤回、时点压力，主版另做年度及前三、等名义、邻域、631期起扩展及504期滚动每126期重选。独立可切换族不含结构改变版，历史正常族纳入分块审计。PBO6/8不利值≤20%，DSR≥95%，126/252非重叠首尾≥60%，最大和前三段≤30/60%，邻域≥70%。历史已见，前瞻0，不晋级。')

def select(obj,**kw):return NS(**(vars(obj)|kw))
def with_symbols(ch,symbols):
    return NS(v2=select(ch.v2,three=select(ch.v2.three,SYMBOLS=tuple(symbols))),full=ch.full)

def direct(days,market,bundle,inputs):
    # Only the selected attack_125 branch of V4, using the causal close permissions.
    out={}
    for d in days:
        on=bundle['signals'][d]['SOXX']['bull'] and market[d]['gross_close']/market[d]['nav']>=.90
        for symbol in eng.v5.GAUGES:
            h=inputs['native_status'][symbol][d]
            on=on and inputs['new_long'][symbol]['ledger'][d]['state'] in ('NORMAL','ATTACK')
            on=on and h['new_allowed'] and not (h['weather'] or h['trend'] or h['ml'] or (h['pending'] and h['pending']['quantity']<0))
        out[d]=1.25 if on else 1.
    return {'attack_125':out}

def portfolio_targets(bundle,plans,short,mode):
    # Removals take effect on a close; no change to outstanding orders.
    v=eng.original
    result,reduced,meta=v.portfolio_targets(bundle,plans,short)
    if mode in ('all','noBand','daily'):return result,reduced,meta
    if mode=='noExtension':
        st=v.study
        simple=eng.frequency.with_globals(v.portfolio_targets,EXIT_RULE=st.Exit(5,None,0.))
        selected=simple(bundle,plans,short)[0]
    elif mode=='noCut':
        st=v.study;bars=bundle['market']['SOXX'];h=bundle['days']
        info=st.prior.indicator_features(bars,h)
        states,confirmed=v.INDICATORS.reversals(dict.fromkeys(h,{'cycle':'normal'}),info,(v.ADX_LIMIT,v.LOW_RSI,v.HIGH_RSI))
        loans=st.targets(h,info,states,confirmed,v.EXIT_RULE)
        selected=st.prior.run_targets(plans,plans,loans,st.selected.attack.protection(bundle,short,plans))
    elif mode=='flat':selected=dict.fromkeys(plans,1.)
    elif mode=='noReversal':selected=reduced
    else:
        assert mode=='noAttack'
        selected=v.portfolio_targets(bundle,dict.fromkeys(plans,1.),short)[0]
    return {d:(selected[d]if d>=main_day else u)for d,u in result.items()},reduced,meta

@lru_cache(None)
def flags(mode):
    dates,px=parent.mod_source()
    if mode in ('SMH','SOXX'):px=px[:,[int(mode=='SMH')]*2]
    p=np.exp(px);r=np.diff(px.mean(1),prepend=px[0].mean())
    return {a.ids[dates[i]]:(bool((p[i]<=p[i-20:i+1].mean(0)).all()),bool(np.sum(r[i-4:i+1]*abs(r[i-4:i+1]))<0))for i in range(21,len(dates))}
class Lean(Candidate):
    def __init__(self,*args):
        super().__init__(*args)
        self.used={};self.spec=rules[self.k]
        self.counts=Counter()
    def short(self,gauge,day,shares,nav,close,previous,pending,actual,permitted=True):
        if actual:self.wait[gauge]=actual<0
        if gauge not in eng.v5.GAUGES or day not in a.ids:return pending
        i=a.ids[day];self.used[gauge,i]=shares*close/nav
        if not (previous and pending and shares) or day<main_day or pending.get('first_signal',pending['signal_date'])!=day:return pending
        k=self.route.get(day,self.k);r=rules[k]
        q=pending['quantity']
        if pending['reason']=='REFILL' and q>0:
            role=0 if self.wait[gauge] else 2
        elif pending['reason']=='WEATHER_COVER' and -shares*(1-1e-10)<q<0:role=3
        else:return pending
        j=i-{'lag':1,'lag2':2}.get(self.case,0)
        x=self.used.get((gauge,j),0.)
        if role==2:
            test=r['earth']
            if test=='shadow':ok=parent.raw[self.c][j]>2.5
            else:ok=(test=='all' or test=='local'and x>r['threshold'])
        elif role==3:
            test=r['metal']
            if test in ('both','fast'):
                weak,down=flags(self.case if self.case in ('SOXX','SMH')else 'both').get(j,(False,False))
                ok=down and (test=='fast'or weak)
            else:ok=test=='all'
        else:ok=False
        last=self.prior.get((gauge,role))
        repeat=bool(last and last[0]>=i-5 and last[1]==k and last[2]>0)
        change=min(.10*abs(q),.025*shares)*(2 if repeat and r['repeat'] else 1)*r['scale'] if ok else 0.
        self.prior[gauge,role]=(i,k,change)
        if self.case=='delay':change=min(last[2],abs(q)*.5,shares*.05) if repeat and last[0]==i-1 else 0.
        if role==3:change=min(change,max(0.,shares-abs(q)))
        new=math.copysign(abs(q)+(change if role==3 else -change),q)
        if self.case=='half'and role!=3:new*=.5
        assert q*new>0 and (role!=3 or new>=-shares-1e-9)
        if change>0:
            self.audit.append(dict(signal=day,day=a.history[i+1] if i+1<len(a.history) else '',role='earth'if role==2 else 'metal',asset='SOXS',
                leg=gauge,side='add'if role==2 else 'trim',repeat=int(repeat),withheld=change/shares,original=q,adjusted=new,local=x))
        return dict(pending,quantity=new)
    def long(self,bundle):
        original=eng.planned_retry(bundle)
        if self.spec['outer']!='daily':return original
        def daily(day,previous,*args):
            fn=eng.v5.limit.long_leg.retry if previous and previous>=main_day else original
            return fn(day,previous,*args)
        return daily
    def build(self):
        original=super().build()
        if self.k in (B,V):return original
        w=eng.frequency.with_globals;v5=original.__globals__['v5'];limit=v5.limit
        keep=tuple(v5.GAUGES)
        def choose(side):return (self.spec[side],)if self.spec[side]else keep
        def short_replay(*args):
            fn=limit.short_leg.short_replay
            ch=fn.__globals__['champion']
            selected=choose('short')
            short=w(fn,champion=with_symbols(ch,selected))(*args)
            values=dict(zip(selected,short['short_series']))
            self.counts['short']=len(values)
            for name in keep:
                if name not in values:
                    key=selected[0];values[name]=values[key]
                    for q in ('native_status','execution_orders','positions','seeds','raw_close_nav'):
                        short[q][name]=short[q][key]
            short['short_series']=[values.get(k,{})for k in ch.v2.three.SYMBOLS]
            return short
        def inject(fn,token,target,env):
            if fn is limit.long_leg.prior.long_replay:
                sym=choose('long')
                env=dict(env,champion=with_symbols(fn.__globals__['champion'],sym))
                actual=eng.local_variant(fn,token,target,env)
                def run(*args):
                    out=actual(*args);self.counts['long']=len(out['new_long'])
                    for name in keep:
                        if name not in out['new_long']:
                            out['new_long'][name]=out['new_long'][sym[0]]
                            out['execution_orders'].extend([dict(o,gauge=name)for o in out['new_long'][name]['execution_orders']])
                    return out
                return run
            return eng.local_variant(fn,token,target,env)
        v5=select(v5,limit=select(limit,short_leg=NS(short_replay=short_replay)))
        def build_replay(*args):
            base=eng.v6.tail.build_replay(*args)
            return w(base,v4=select(eng.v5.v4,rules=NS(targets=direct)),capped_replay=lambda *a,**k:None)
        mode=self.spec['outer']
        def out(bundle,plans,short):
            goals=portfolio_targets(bundle,plans,short,mode)
            self.counts['gear_changes']=sum(goals[0][d]!=u for d,u in eng.original.portfolio_targets(bundle,plans,short)[0].items()) if mode!='all'else 0
            return goals
        v6=select(eng.v6,tail=NS(build_replay=build_replay))
        result=w(original,local_variant=inject,v5=v5,v6=v6,original=NS(portfolio_targets=out))
        return result

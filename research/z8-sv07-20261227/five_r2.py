"""SV07-SV11: five sequential V7 interventions. Historical engine and registration remain unchanged."""
from pathlib import Path
import math,sys, json, hashlib, csv, inspect, time, os
from types import FunctionType
H=Path(__file__).resolve().parent
UP=H.with_name('z8-sv04-20261227')
sys.path[:0]=[str(Path.cwd()),str(UP)]
import inner as a
from baseline import gate,source as mod_source,mod,eng,eligible,verify_base,hashes,save,freeze,finish,load,digest,npstore,costs,first,main_day,R,V
from collections import defaultdict
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from tools.market.jm8_v11 import write_frozen

ROOT=R/'z8-sv07-11_20261227'
failed=ROOT/'single'
single=ROOT/'single-r2'
combo=ROOT/'combo'
B=V;J='Z8.J01-vote-style25@0.1.0'
roles=['wood','fire','earth','metal','water']
def version(n,name):return f'Z8.SV{n:02d}-{name}@0.1.0'
def paired(k):return J if k==B else k.replace('@','-J01@')
singles=[version(7+i,s) for i,s in enumerate(roles)]
chain=[singles[0]]+[version(7+i,'through'+roles[i].title())for i in range(1,5)]
K=chain[-1]
minus=[version(11,'without'+s.title())for s in roles]
near=[version(11,k)for k in ['fast','slow','low','high','light','more']]
# role bits, long and short lookbacks, V7 industry-direction threshold, action size
def design(mask,n=21,f=5,cap=2.5,strength=1.):return (mask,n,f,cap,strength)
spec={B:design(0),**{k:design(1<<i)for i,k in enumerate(singles)},
      **{k:design(2**(i+1)-1)for i,k in enumerate(chain)},**{k:design(31^(1<<i)) for i,k in enumerate(minus)}}
minus[-1]=chain[3]  # omitting water has exactly the through-metal identity
del spec[version(11,'withoutWater')]
spec.update(dict(zip(near,[design(31,16,4),design(31,26,6),design(31,cap=2.25),design(31,cap=2.75),design(31,strength=.75),design(31,strength=1.25)])))
substitutes=[version(11,'onlySOXX'),version(11,'onlySMH')]
for k in substitutes:spec[k]=design(31)
keys=[B,K,*[k for k in spec if k not in (B,K)]]
events=a.events

def protocol():
    old=verify_base()
    old.update(interrupted=digest(failed/'failed_run.json'),first=digest(failed/'protocol.json'),repair='基线首轮缺少math导入。补齐依赖，不改变任何交易规则和时点。')
    old['prior']=hashes(a.run5)
    old['signal']=hashes(R/'z8-sv02_20261227')
    src=[H/'five.py',H/'five_r2.py',UP/'inner.py',UP/'baseline.py',Path(mod.__file__),Path(eng.__file__)]
    old['versions']={v.name:digest(v) for v in src}
    return dict(strategy_id='Z8.SV07–11',strategy_version='0.1.0',baseline=B,controls=[B,*singles],variants=spec,
     capital=1.,costs={c:eng.v5.v4.PARAMETERS['costs'][c]for c in costs},windows=['2017-01-03',first,main_day,'2025-09-05','2026-12-10'],
     data_visibility=old,parameters=dict(primary=K,names=roles,singles=singles,sequence=chain,minus=minus,neighbors=near,family=keys,events=events,
      premise='木防试错过早、火防持盈过早收缩、土控同向风险、金增强下行已准保护、水减少无效补差。单项同基准与依次加入同步比较。若信号只由个别危机支持，方向反转或成本、退出恶化，则不可晋级。',
      support='先查原V7主窗订单日。恢复REFILL 46日，4/16、5/21、6/26短长下行同占优14/11/12日；普通补空70日中原方向超过2.25/2.5/2.75倍33/27/14日；天气减持两尺同弱且短期下行占优40/32/27日；双强正波动占优的同档减持7/9/8日，主值按21期去重仅4次。水沿用上轮仅少加19笔10日。记录稀疏分布，未将订单日当独立事件。',
      rule='原V7影子收盘方向3*(SOXL-SOXS)。木仅防守后首次新REFILL且5/21下行均方根均高于上行，少补；火仅原同档减仓，双强且21上行高于下行，少减；土仅普通新REFILL且影子方向>2.5，少加；金仅全弱且5日下行占优，对原部分WEATHER_COVER多退；水是SV05-add双尺非同强、下行占优、普通增量相对持仓不超6倍行业均方根时少加。前四项首步为原请求10%，分别封顶当前持有量2.5%、1%、2.5%、2.5%；水首步25%和2.5%。同腿同项5共同日内再次确认上限翻倍。火只在减持不属于退出时作用。保持原风险减持、换档换标、初建、未平余量不变。取消档位时不自动补偿。',
      sequencing='首批按木火土金水提交单项和前缀，随后逐项撤除及邻域。表中mask按1/2/4/8/16位序，n为长窗，f为短窗，cap为方向上限，strength为修正强度。主版为全部联合，不事后改优。参考SV05已有结果，非独立新样本。'),
     execution='日级纽约共同收盘、下一原交易窗口，沿用历史限价与盘口模拟、借款、资金费、减持、周首增配和开盘170%约束。主试验2021-10-06才激活。early单列2019-09-03以后预热至主窗前。delay只允许前一日信号有下一共同日同类同向新订单时应用原修正，不补造过期订单；lag延迟一日观察。half对原计划普通维护及新补空仅提交一半，非完整交易所部分成交。',
     scoring='净复利、Calmar双成本改善，回撤不增及z2-robustness@1.0.0。首尾126/252、6/8块PBO、DSR与历史敏感性、13段逐一和前三交叉、逐年撤回、按日历时间扩展和504训练，隔一期第631号起每126按双成本较低Calmar重选，实际重放。同均值名义归因。单项最优无自动采用资格。旧样本不补认前瞻。')

@lru_cache(None)
def indicators(n,f,asset):
    ds,px=a.source()
    if asset!='both':px=px[:,[int(asset=='SMH')]*2]
    x=np.diff(px.mean(1),prepend=px[0].mean())
    def roll(k):
        w=np.lib.stride_tricks.sliding_window_view(x,k)
        return np.r_[np.zeros(k-1),(w*abs(w)).mean(1)]
    p=np.exp(px);mean=np.lib.stride_tricks.sliding_window_view(p,n,axis=0).mean(2)
    price=p[n-1:];up=(price>mean).all(1);down=(price<=mean).all(1)
    rms=np.sqrt(np.mean(np.lib.stride_tricks.sliding_window_view(x,n)**2,1))
    sn=roll(n);sf=roll(f)
    return {ds[t]:(sn[t],sf[t],up[t-n+1],down[t-n+1],rms[t-n+1]) for t in range(n,len(ds))}
def initialize():
    global raw,runner
    a.initialize()
    with np.load(R/'z8-sv02_20261227'/'exact.npz')as z:
        assert a.history==z['ds'].tolist()
        raw={c:3*(z[c+'_share'][:,1]-z[c+'_share'][:,0]) for c in costs}
    # Local adapter, without changing any historical module globals.
    src=inspect.getsource(a.trial)
    needle='engine=eng.frequency.with_globals(eng.replay,planned_retry=patch.make)'
    assert src.count(needle)==1
    src=src.replace(needle,'engine=patch.build()')
    env=dict(vars(a),Size=Intervention,run5=single)
    exec(compile(src,'<SV07-11 receiver>','exec'),env)
    runner=env['trial']
class Intervention(mod.Patch):
    def __init__(self,c,k,case,schedule):
        self.c=c;self.k=k;self.case=case;self.route=schedule or {}
        self.audit=[];self.prior={};self.wait=defaultdict(bool)
    def adjust(self,day,leg,asset,role,qty,amount):
        if day<(first if self.case=='early'else main_day) or (self.case=='early'and day>=main_day):return amount
        pos=a.ids[day];time_index=pos-int(self.case=='lag')
        key=self.route.get(day,self.k)
        bits,n,f,cap,factor=spec[key]
        gauge=key.split('-only')[-1].split('@')[0] if key in substitutes else 'both'
        obs=a.history[time_index]
        info=indicators(n,f,gauge).get(obs)
        if info is None:return amount
        lng,short,up,down,sigma=info
        direction=raw[self.c][time_index]
        signal=[short<0 and lng<0,up and lng>0,direction>cap,down and short<0,
                not up and lng<0 and abs(amount/qty)<=6*sigma][role]
        eligible=bool((bits & (1<<role)) and signal)
        prior=self.prior.get((leg,asset,role))
        repeat=bool(prior and prior[0]>=pos-5 and prior[1]==key and prior[2]>0)
        pace=(2. if repeat else 1.)*factor
        frac=.25 if role==4 else .10
        bound=.01 if role==1 else .025
        change=min(frac*abs(amount),bound*abs(qty))*pace if eligible else 0.
        self.prior[leg,asset,role]=(pos,key,change)
        if self.case=='delay':
            change=min(prior[2],abs(amount)*.5,abs(qty)*.05) if repeat and prior[0]==pos-1 else 0.
        if role==3:change=min(change,max(0.,abs(qty)-abs(amount)))
        new=math.copysign(abs(amount)+(change if role==3 else -change),amount)
        if self.case=='half'and role!=3:new*=.5
        assert amount*new>0 and (role!=3 or -qty-1.e-9<=new<=amount)
        self.audit.append(dict(signal=day,day=a.history[pos+1] if pos+1<len(a.history) else '',role=roles[role],asset=asset,
            side='trim' if role in (1,3) else 'add',eligible=int(eligible),repeat=int(repeat),withheld=change/abs(qty),
            original=amount,adjusted=new,direction=direction,long_balance=lng,short_balance=short,strong=int(up),weak=int(down)))
        return new
    def short(self,gauge,day,shares,nav,close,previous,pending,actual):
        if actual:self.wait[gauge]=actual<0
        if gauge not in eng.v5.GAUGES or not previous or not pending or not shares:return pending
        if pending.get('first_signal',pending['signal_date'])!=day:return pending
        if pending['reason']=='REFILL' and pending['quantity']>0:role=0 if self.wait[gauge] else 2
        elif pending['reason']=='WEATHER_COVER' and -shares*(1.-1.e-10)<pending['quantity']<0:role=3
        else:return pending
        return dict(pending,quantity=self.adjust(day,gauge,'SOXS',role,shares,pending['quantity']))
    def long(self,bundle):
        original=eng.planned_retry(bundle)
        refs={}
        def wrapper(day,previous,cash,quantity,asset,last,targets,market,execution,fee,residual):
            o=original(day,previous,cash,quantity,asset,last,targets,market,execution,fee,residual)
            if not eligible(o,quantity,asset,residual,previous,targets,bundle):return o
            if id(targets)not in refs:refs[id(targets)]=(len(refs),targets)
            role=4 if o[1]*quantity>0 else 1
            amt=self.adjust(previous,('long',refs[id(targets)][0]),asset,role,quantity,o[1])
            return o[0],amt,o[2],o[3]
        return wrapper
def trial(job):return runner(job)
def run():
    ROOT.mkdir(exist_ok=True)
    freeze(single,protocol())
    print('frozen',digest(single/'protocol.json'),flush=True)
    from concurrent.futures import ProcessPoolExecutor
    start=time.time()
    ds=mod_source()[0];offset=ds.index(main_day);d=ds[offset:];paths={};meta=[]
    def batch(pool,items):
        for task,val in zip(items,pool.map(trial,items)):
            c,k,t,sched=task
            paths[c,k,t]=val
            meta.append(dict(i=len(meta),cost=c,key=k,case=t,schedule=sched or {}))
            if len(meta)%5==0 or len(meta)<=2:print(len(meta),round(time.time()-start),flush=True)
    def nav(c,k):return paths[c,k,'normal']['x'][offset:,0]
    table=[]
    with ProcessPoolExecutor(int(os.environ.get('SV_WORKERS','2')),initializer=initialize)as pool:
        batch(pool,[(c,B,'normal',None)for c in costs])
        for step,label in enumerate(roles):
            batch(pool,[(c,k,'normal',None)for k in dict.fromkeys([singles[step],chain[step]])for c in costs])
            print('stage complete',label,flush=True)
        batch(pool,[(c,k,'normal',None)for k in keys if k!=B and k not in singles+chain for c in costs])
        extra=[(c,k,t,None)for t,ks in [('early',[B,K]),('delay',[K]),('lag',[K]),('half',[B,K])]for k in ks for c in costs]
        for c in costs:
            for j,(a,b)in enumerate(events):extra.append((c,K,'omit'+str(j),dict.fromkeys(d[a:b],B)))
            for yr in sorted(set(t[:4]for t in d[:-1])):
                extra.append((c,K,'year'+yr,{t:B for t in d[:-1]if t[:4]==yr}))
        for src in costs:
            x=np.log(nav(src,K)/nav(src,B))
            val=[x[b]-x[a]for a,b in events];top=sorted([i for i,v in enumerate(val)if v>0],key=lambda i:-val[i])[:3]
            sw={t:B for i in top for t in d[events[i][0]:events[i][1]]}
            for c in costs:extra.append((c,K,'remove3_'+src,sw))
        for length in [0,504]:
            plan=dict.fromkeys(d[:631],B)
            for i in range(631,len(d)-1,126):
                stop=min(i+126,len(d)-1);a=max(126,i-length-1)if length else 126
                ratings={k:min(gate.engine.nav_stats(nav(c,k)[a:i],d[a:i])['calmar'] for c in costs)for k in keys}
                pick=max(keys,key=lambda k:ratings[k])
                plan.update(dict.fromkeys(d[i:stop],pick))
                table.append(dict(length=length,start=d[i],end=d[stop],train_start=d[a],train_end=d[i-1],choice=pick,rating=ratings[pick]))
            for c in costs:extra.append((c,K,'walk'+str(length),plan))
        batch(pool,extra)
    arr={'dates':ds}
    for q in meta:
        z=paths[q['cost'],q['key'],q['case']]
        for j,y in z.items():
            if j!='log' or q['case']=='normal':arr[str(q['i'])+'_'+j]=y
    save(single,'folds',table)
    npstore(single,'paths',**arr);write_frozen(single/'index.json',meta)
    print('done',len(meta))
if __name__=='__main__':
    try:run()
    except Exception as exc:
        if (single/'protocol.json').is_file() and not(single/'failed_run.json').exists():
            write_frozen(single/'failed_run.json',dict(protocol_sha256=digest(single/'protocol.json'),error=str(exc)[:400]))
        raise




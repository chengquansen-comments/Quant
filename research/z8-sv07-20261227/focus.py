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
single=ROOT/'focus'
combo=ROOT/'focus-combo'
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

import five_r2 as parent
existing=parent.single
K=version(12,'earthMetal')
near=[version(12,t) for t in ('cap225','cap275','step75','step125','short4','short6')]
extra_rules={K:design(12),near[0]:design(12,cap=2.25),near[1]:design(12,cap=2.75),
    near[2]:design(12,strength=.75),near[3]:design(12,strength=1.25),near[4]:design(12,16,4),near[5]:design(12,26,6)}
spec.update(extra_rules)
keys=[B,K,*parent.keys[1:],*near]
neighbors=near
def file_for(c,k):
    return existing/'parts'/(c+'_'+('base' if k==B else k.split('-')[1].split('@')[0])+'_normal.npz')
def protocol():
    p=parent.protocol()
    p.update(strategy_id='Z8.SV12',variants=spec,controls=[B,parent.K,singles[2],singles[3]])
    p['parameters'].update(primary=K,neighbors=near,family=keys,
        sequencing='在看到木火土金水单项与累计主窗之后，保留相同参数只启用土金。主候选不按结果重选，旧22项全部保留在扩展研究族。属于见过样本的后续解释，不能追认为前瞻。')
    p['data_visibility'].update(previous=digest(existing/'protocol.json'),model=digest(Path(__file__)),
        inherited={file_for(c,k).name:digest(file_for(c,k))for c in costs for k in parent.keys})
    return p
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
def trial(job):
    c,k,case,sch=job
    if case=='normal' and k in parent.keys:
        p=file_for(c,k);cfg=load(single/'protocol.json')['data_visibility']
        assert digest(p)==cfg['inherited'][p.name]
        with np.load(p)as z:
            assert z['stamp'].item()==cfg['previous']
            return {key:z[key]for key in z.files if key!='stamp'}
    return runner(job)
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
        batch(pool,[(c,k,'normal',None)for k in keys for c in costs])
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




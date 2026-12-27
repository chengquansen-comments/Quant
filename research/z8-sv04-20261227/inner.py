"""SV05. Isolated changes to ordinary same-target maintenance sizing before any fills."""
from baseline import *
from functools import lru_cache
import time, traceback, os, gc
import baseline
run5=R/'z8-sv05_20261227'
def tag(name):return 'Z8.SV05-'+name+'@0.1.0'
B=V;K=tag('flow')
# mode, daily volatility window, normalized gap bound, withheld fraction, used gauge(s)
rules={B:('base',21,2.,0.,'both'),K:('flow',21,2.,.25,'both')}
for name in ['trim','add','noise','trend','energy','all']:
    rules[tag(name)]=(name,21,2.,.25,'both')
for name,n,z in [('fast',16,2.),('slow',26,2.),('tight',21,1.5),('wide',21,2.5)]:
    rules[tag(name)]=('flow',n,z,.25,'both')
for name,q in [('light',.15),('more',.35)]:
    rules[tag(name)]=('flow',21,2.,q,'both')
for name in ['SOXX','SMH']:rules[tag(name)]=('flow',21,2.,.25,name)
keys=list(rules);neighbors=keys[8:14]
events=load(R/'z8-sv01-r2_20261227'/'protocol.json')['parameters']['events']
def protocol():
    stamps=verify_base()
    stamps.update(parent=hashes(baseline.out),model=digest(Path(__file__)),rules=digest(Path(gate.__file__)))
    return dict(strategy_id='Z8.SV05',strategy_version='0.1.0',baseline=B,controls=[B,tag('noise'),tag('all')],
        variants=rules,windows=['2017-01-03',first,main_day,'2025-09-05','2026-12-10'],capital=1.,
        costs={c:eng.v5.v4.PARAMETERS['costs'][c] for c in costs},data_visibility=stamps,
        parameters=dict(primary=K,neighbors=neighbors,events=events,family=keys,trial_history='SV01–04和Z6同档维护既有结果可见。完整历史搜索族不齐，DSR另测2808+本轮，前瞻0。',
         support='先核原始委托。2021-10-06起主压同档289笔，减持104日，加仓76日。按原数量/持有量除三倍行业波动，2以内减持主/压74/72日，外侧32/34日；加仓28日、外侧48日。再排除双弱减持和双强加仓，仅主23/11日。1.5、2.5作邻域，样本集中，分小步。',
         premise='同档小额反复归位可能在趋势中卖出过早、在下行中补仓太快。若作用被少数标的、报价、市场阶段或敞口解释，或恶化尾部与修复，则否定。重点考察成交与撤销后整账复利。',
         rules='原同标的同档位长腿，非首次、非换标、非退出、无余单。SOXS/SOXL统一规则。原数量占现持比例不超过3倍行业均方根日波动的2倍。两尺日均线21期；不双弱且正部均方根较高时少减，不双强且负部较高时少加。首步暂留原量25%且最多持有股数2.5%；5个共同日内同向再触发最多50%及5%。失去资格按当日原单，不补造原单。noise只看小额，trend只看均线与小额，energy只看方向波动与小额，all对所有维护按原量分步，trim/add只改一边；不改硬风控和短腿。',
         timing='主试验从2021-10-06收盘生效；早期单独从2019-09-03预热启动作迁移。历史共同交易日与每周首开限制继承，先用前收再用次日成交。lag仅延迟市场确认，delay仅让前日已形成的修正授权在次日存在同向合格原单时生效，上限不超过前一日修正量。half约束当日同档订单上限，stress为原压力成本，费用和现金连续。'),
        execution='从原四个模块逐单重建。按日决策，原盘前/开盘、借款、资金费、挂单、部分成交、余量、资本上限和调资重放。单位初始复利；母本逐日、逐笔核对。无实盘。',
        scoring='预定主版。双成本净年化及Calmar提高、最大回撤不升，原保护上限与稳健性不放松。双成本较低Calmar排序，6/8块PBO、DSR、126/252首尾、13段逐一与前三双成本交叉撤回、年度撤回、邻域、同平均名义、504与扩展训练从631期起隔1期每126重选。独立V7取收盘风险，完整组合需另列，未通过不晋升。')
@lru_cache(None)
def facts(n,gauge):
    ds,px=source()
    if gauge=='both':return indicators(n)
    x=px[:,int(gauge=='SMH')];r=np.diff(x,prepend=x[0])
    w=np.lib.stride_tricks.sliding_window_view(r,n);p=np.exp(x);ma=np.lib.stride_tricks.sliding_window_view(p,n).mean(1)
    return {ds[i]:(float(np.mean(w[i-n+1]**2)**.5),p[i]>ma[i-n+1],p[i]<=ma[i-n+1],
      float(np.mean(w[i-n+1].clip(0)**2)**.5),float(np.mean(w[i-n+1].clip(max=0)**2)**.5),r[i])for i in range(n,len(ds))}
def initialize():
    global bundle,inputs,history,ids
    bundle=mod.bundle_cache()
    inputs={c:eng.scenario_inputs(bundle,c) for c in costs}
    history=list(bundle['sample']);ids={day:i for i,day in enumerate(history)}
class Size:
    def __init__(self,c,k,case,schedule):
        self.c=c;self.k=k;self.case=case;self.schedule=schedule or {}
        self.audit=[];self.state={}
    def make(self,bundle):
        initial=eng.planned_retry(bundle)
        def retry(day,previous,cash,quantity,asset,last,targets,market,execution,fee,residual):
            o=initial(day,previous,cash,quantity,asset,last,targets,market,execution,fee,residual)
            if previous< (first if self.case=='early' else main_day) or not eligible(o,quantity,asset,residual,previous,targets,bundle):return o
            if self.case=='early' and previous>=main_day:return o
            t=ids[previous];k=self.schedule.get(previous,self.k)
            mode,n,bound,frac,gauge=rules[k]
            obs=history[t-int(self.case=='lag')]
            info=facts(n,gauge).get(obs)
            if info is None:return o
            vol,strong,weak,up,down,r=info
            add=o[1]*quantity>0
            z=abs(o[1]/quantity)/max(3.*vol,1e-12)
            trend=not (strong if add else weak)
            energy=down>up if add else up>down
            use=mode!='base' and (mode=='all' or z<=bound)
            if mode in ('trim','add'):use=use and add==(mode=='add')
            if mode in ('flow','trim','add','trend'):use=use and trend
            if mode in ('flow','trim','add','energy'):use=use and energy
            key=(id(targets),asset)
            prior=self.state.get(key)
            repeat=bool(prior and prior[0]>=t-5 and prior[1]==add and prior[2]>0 and prior[3]==k)
            rate=frac*(2 if repeat else 1)
            hold=min(abs(o[1])*rate,abs(quantity)*(.05 if repeat else .025)) if use else 0.
            self.state[key]=(t,add,hold,k,targets)
            if self.case=='delay':
                hold=min(prior[2],abs(o[1])*.5,abs(quantity)*.05) if repeat and prior[0]==t-1 else 0.
            new=math.copysign(abs(o[1])-hold,o[1])
            if self.case=='half':new*=.5
            assert abs(new)<=abs(o[1])+1e-12 and new*o[1]>0
            self.audit.append(dict(signal=previous,day=day,asset=asset,side='add' if add else 'trim',repeat=int(repeat),
                norm=z,strong=int(strong),weak=int(weak),up=up,down=down,original=o[1],adjusted=new,
                withheld=hold/abs(quantity),requested=abs(o[1]/quantity)))
            return (o[0],new,o[2],o[3]) if new!=o[1] else o
        return retry
def trial(job):
    c,k,case,schedule=job
    stamp=digest(run5/'protocol.json')
    file=run5/'parts'/(c+'_'+('base'if k==B else k.split('-')[1].split('@')[0])+'_'+case+'.npz')
    if file.exists():
        with np.load(file) as z:
            assert z['stamp'].item()==stamp
            return {j:z[j]for j in z.files if j!='stamp'}
    patch=Size(c,k,case,schedule)
    engine=eng.frequency.with_globals(eng.replay,planned_retry=patch.make)
    res,_,_=engine(bundle,inputs[c])
    book,_,market,orders,_,short,long=res
    assert book['status']=='ok'
    rows=book['ledger'];begin=ids[first];seam=ids[main_day]
    ref=history[begin:]
    assert len(rows)==2499 and [q['date'] for q in rows]==history
    if k==B and case=='normal':
        b,m,o,g=mod.reference(c)
        assert mod.clean(rows)==b and mod.clean(market)==m
        assert sorted(json.dumps(q,sort_keys=True)for q in o)==sorted(json.dumps(q,sort_keys=True)for q in orders)
    cols=['nav','before_open','gross_close','gross_open','gross_post_open','overlay_fee','borrow_cost','units','capital_multiple_close']
    x=np.array([[q[k]for k in cols]for q in rows[begin:]])
    assert max(x[:,3:5].max(0))<1.700001 and x[:,0].min()>0
    exposure=np.array([[q['units']*market[q['date']]['close_signed_notional'][s]/q['nav'] for s in ('SOXS','SOXL','SPY')]for q in rows[begin:]])
    np.testing.assert_allclose(abs(exposure).sum(1),x[:,2],atol=1e-8)
    count=np.zeros((len(x)-1,8))
    for o in orders:
        i=ids[o['date']]-begin
        if i<1:continue
        j=eng.v5.LAYOUT.index((o['leg'],o['gauge']))
        coeff=1./short['seeds'][o['gauge']] if o['leg']=='short' else 1.
        m=market[o['date']]
        count[i-1,0]+=1
        request=abs(o['quantity'] if o['leg']=='short' else o['signed_quantity'])
        count[i-1,1]+=int(request>1.e-15 and abs(o['filled_quantity'])>=request-1.e-12)
        count[i-1,2]+=int(abs(o['filled_quantity'])>0)
        for a in o['fills']:
            pre=a['phase']=='pre'
            scale=m['prior_units'if pre else 'units'][j]*x[i-int(pre),7]*coeff/x[i-1,0]
            qty=abs(a['signed_quantity']*a['price'])*scale
            count[i-1,3]+=qty
            count[i-1,4]+=float(a.get('fee',0))*scale
            count[i-1,5]+=1
            if o['leg']=='long':count[i-1,6]+=qty
        count[i-1,7]+=int(o['leg']=='long')
    outer=np.array([abs(x[i,7]-x[i-1,7])*market[d]['gross_post_open']/x[i-1,0] for i,d in enumerate(ref)if i])
    result=dict(x=x,exposure=exposure,execution=count,outer=outer,log=json.dumps(patch.audit,default=float))
    npstore_path(file,stamp=stamp,**result)
    return result
def npstore_path(file,**kw):
    buf=io.BytesIO();np.savez_compressed(buf,**kw);atomic_write(file,buf.getvalue())
def branch(k):return k!=B and k in rules
def run():
    freeze(run5,protocol())
    print('frozen',digest(run5/'protocol.json'),flush=True)
    from concurrent.futures import ProcessPoolExecutor
    start=time.time()
    ds=source()[0];offset=ds.index(main_day);d=ds[offset:];paths={};meta=[]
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
    save(run5,'folds',table)
    npstore(run5,'paths',**arr);write_frozen(run5/'index.json',meta)
    print('done',len(meta))
if __name__=='__main__':
    try:run()
    except Exception as exc:
        if (run5/'protocol.json').is_file() and not(run5/'failed_run.json').exists():
            write_frozen(run5/'failed_run.json',dict(protocol_sha256=digest(run5/'protocol.json'),error=str(exc)[:400]))
        raise


"""JX124–126. Fixed capital. Retain a portion of old inventory only, with explicit collateral."""
from .z8_jx123_exits import *
from . import z8_jx123_exits as exits,z8_jx124_guard as guard124,z8_jx124_part as partial
from .z3_short_lots import TABLE,g
out=ROOT/'trial'
references=[j1,j93,j109]
spec={};main=[];near={};controls=[]
def add(n,name,kind,life=5,share=.50,charge=.40,fraction=.25,gross=1.10):
    k=f'Z8.JX{n}-{name}@0.1.0';spec[k]=dict(kind=kind,life=life,share=share,charge=charge,fraction=fraction,gross=gross);return k
for n,label,kind in [(124,'profit','profit'),(125,'separate','all'),(126,'realized','bank')]:
    k=add(n,label,kind);main.append(k)
    near[k]=[add(n,label+'-short',kind,3),add(n,label+'-long',kind,10)]
    controls.append(add(n,label+'-full',kind,charge=1.))
controls+=[add(124,'positive','gain'),add(124,'trend','trend'),add(125,'quarter','all',share=.25),add(125,'threeQuarter','all',share=.75),add(125,'strict','all',gross=.90),add(125,'halfCash','all',charge=.5),add(126,'low','bank',fraction=.125),add(126,'high','bank',fraction=.5)]
tests=main+controls;variants=list(spec);focus=main[1]
no_policy=dict(kind='none',life=0,share=0.,charge=1.,fraction=0.,gross=.90)
def engine(c,k,mode='normal',schedule=None):
    def policy(i):return rules[i]
    def leg(key):return flow if key in spec or key==j109 else original if key==j1 else key
    active=k;rules=[];steps={};vol=inputs().sd.copy()
    for i in range(len(du.dates)):
        if schedule and i in schedule:
            active=schedule[i];steps[i]=leg(active)
        rules.append(spec.get(active,no_policy))
        if active in (j1,j93):vol[i]=100.
    gf=partial.bind if mode in ('half3','block3')else guard124.bind
    fn=locally(gf,execution_case='half' if mode=='half3'else 'blocked',volatility=vol,symidx={s:j for j,s in enumerate(names)},policy_at=policy,omit_oil=mode=='replace')
    proxy=locally(src53.bind,Recipe=first96.Rule,localguard=SimpleNamespace(bind=fn))
    return proxy(c,leg(k),'normal' if mode in ('half3','block3','replace')else mode,schedule=steps or None)
scenes=[('moderate',.75,.15,.05),('severe',1.,.30,.10),('guard',1.1,.30,.10),('extreme',1.3,.45,.15)]
def pressures(core,third,shock,drop,mm):
    stress=-np.sign(core)*np.abs(g.SEVERE)*shock
    nominal=abs(core*(1.+stress))*size
    loss=-(core*stress).sum(1)
    for v,(caps,rates,cum) in zip(nominal.T,TABLE):
        x=np.searchsorted(caps,v);assert max(x)<len(caps)
        loss+=1.05*(v*rates[x]-cum[x])/size
    return loss+third*(drop+1.05*mm*(1-drop)+.01)
def worker(t):
    c,k,mode=t;y=engine(c,k,mode)
    z=fix.diagnostics(y,c,size);b=z['book']
    core=np.column_stack((z['hold'][:,:4,0],y.source['chosen'][:,4:]))/size
    tr=y.trace;val=lambda n:np.array([q[n]for q in tr])
    assert max(val('slots'))<=3 and min(val('reserve')-val('prior'))>=-1.e-9
    np.testing.assert_allclose(val('old_full'),val('prior')+val('returned'),atol=1.e-10)
    np.testing.assert_allclose((val('bank')+val('profit'))*size,np.r_[0.,np.cumsum(val('third'))[:-1]],atol=1.e-5)
    np.testing.assert_allclose(g.stress(core,g.SEVERE,size,TABLE),b[:,22],atol=1.e-10)
    old=val('pre_core');goal=val('goal_core')
    live=b[:,5]/size
    # Turnover envelope includes both sides of a reversal. Correlated assets receive no offset.
    stacked=np.maximum(abs(old),abs(goal))+np.where(old*goal<0.,np.minimum(abs(old),abs(goal)),0.)
    stacked*=np.sign(-g.SEVERE)
    keep=(val('hold')>1.e-10)|(val('returned')>1.e-10)
    stress=[];vectors=[]
    for name,shock,drop,mm in scenes:
        for label,weights,v in [('close',core,live),('overlap',stacked,val('opening_overlap'))]:
            signal=pressures(weights,v,shock,drop,mm)
            hit=signal>=1.
            stress.append(dict(cost=c,key=k,scenario=mode,test=name,clock=label,peak=signal.max(),date=tr[int(signal.argmax())]['day'],days85=sum(signal>.85),days100=sum(hit),episodes=sum(np.diff(np.r_[0,hit].astype(int))>0),keep_days=sum(keep),keep_peak=max(signal[keep],default=0.),keep85=sum(keep&(signal>.85)),keep100=sum(keep&hit)))
            vectors.append(signal)
    log=[]
    if mode=='normal' or k in main+references:
        for i,q in enumerate(tr):
            log.append(dict(cost=c,key=k,scenario=mode,held=','.join(s for s in names if q[s+'_qty']>1.e-10)or'CASH',**{n:q[n]for n in 'signal day winner equity room reserve prior old_full budget goal actual_usd returning bank profit cratio vratio resize fee third turn short pushed release age_hold hold retained request_usd head blocked returned skip rate opening_overlap live_nominal slots'.split()}))
    return ({n:z[n]for n in ('nav','cal','book')},log,stress,np.stack(vectors))
def run():
    out.mkdir(parents=True,exist_ok=True)
    with catalog_lock(out):
        p=read_json(exits.out/'protocol.json')
        assert digest(g.TIERS)==read_json(g.RUN/'protocol.json')['data_visibility']['tiers']
        for file,h in read_json(last.out/'protocol.json')['data_visibility']['code'].items():assert digest(Path(__file__).with_name(file))==h
        for f,h in read_json(du.inputs.out/'results.json')['results']['cache'].items():assert digest(du.inputs.raw/f)==h
        jobs=[(c,k,mode)for mode in cases for k in ([*references,*variants]if mode=='normal'else [*references,*tests]if mode=='delay'else [*references,*main]if mode in ('half3','block3','stuck','finance')else main if mode=='replace'else [*references,*main])for c in cost]
        p.update(strategy_id='Z8.JX124-126',strategy_version='0.1.0',baseline=j1,capital=size,variants=spec,controls=references+controls,
          parameters=dict(primary=main,neighbors=near,events=m.groups(),cases=cases,tasks=jobs,shocks=scenes,severe=g.SEVERE.tolist(),split=982,support='JX109主成本44笔额度退出，27笔盈利，24笔盈利扩张，17笔非盈利；不按盈亏筛选为主检验。'),
          execution='原JX109固定7.5万，目标日收盘，次开，首次限价和345不变。仅额度为零且标的未变化时保留不超过原数量50%、权益10%，3/5/10期，不增加旧数量。124持续浮盈并扩张，125不筛，126按累计已实现净盈余减当前未实现亏损的正数乘25%限制名义。利润为限额，外提资金不作为本金。起始退出日仍锁定全部旧名义，次收盘才对实际确认保留部分按40%预留，其余未卖按全额。满额预留对照为100%。旧仓归还前不重复调拨，恢复时回原目标。压力或核心需求优先，撤销后不重启旧许可。全时钟平移额外一期，半成、首次卖出阻断保留余量。按主压单边10/30基点，另以年5/10%毛名义占用费反证。',
          scoring='核心原七腿交易所冻结分档，持有前不抵销取大，1.1倍严重冲击及第三仓40%风险预算，合计压力至多85%。保留旧名义允许组合毛名义上限1.10，对照0.90；不放宽正常开仓规则。第三仓保证金为代理。收盘及新仓先成旧仓仍在均测试，后者仅为反事实风险包络。相对J01、JX93、JX109及满额预留同窗评价。主压较低Calmar；原20点或降5点、期限邻域、126/252、滚动631起每126期、事件撤回、匹配平均名义、延迟和PBO/DSR。未满足安全及完整证据不晋升。',
          data_visibility=dict(parent={d.name:checked(d)for d in [exits.out,last.out,prior109.out,first96.out,panel.out,fix.root]},tiers=digest(g.TIERS),code={Path(k).name:digest(Path(k))for k in [__file__,guard124.__file__,partial.__file__,g.__file__,m.__file__,fix.__file__,fix.fixedlib.__file__,first96.__file__]}))
        freeze(out,p)
        state=prepare();ix=du.ctx['main','funded'].ix
        base={c:saved(c)for c in cost};rows=[];logs=[];paths=[];segments=[];risk=[];pressure=[]
        meta=data(last.out,'metrics')
        def take(t,z):
            c,k,mode=t
            for phase,l,h in report.spans if mode=='normal'else [report.spans[0]]:
                q=report.comp(z['book'][l:h],c,l,h,z,base[c],du.dates,ix,size)
                (rows if phase=='all'else segments).append(dict(key=k,cost=c,scenario=mode,phase=phase,**q))
            paths.append(z)
        with np.load(last.out/'paths.npz')as zz,ProcessPoolExecutor(3,initializer=boot,initargs=(state,))as pool:
            old={n:zz[n]for n in ('nav','cal','book')}
            for i,(t,(z,log,r,vector))in enumerate(zip(jobs,pool.map(worker,jobs))):
                c,k,mode=t
                if k in references:
                    h=next(ii for ii,q in enumerate(meta)if q['cost']==c and q['key']==k and q['scenario']==mode)
                    for n in old:np.testing.assert_allclose(z[n],old[n][h],rtol=1.e-9,atol=1.e-6,err_msg=str(t))
                take(t,z);logs.extend(log);risk.extend(r);pressure.append(vector)
                if i%12==0:print(i+1,len(jobs),flush=True)
                if i+1==2*(len(variants)+len(references)):
                    store(out/'normal.npz',nav=np.stack([q['nav']for q in paths]),dates=du.dates,keys=[q['key']for q in rows])
        for n,r in [('metrics',rows),('segments',segments),('ledger',logs),('stress',risk)]:rowsave(out,n+'.csv',r)
        store(out/'paths.npz',dates=du.dates,pressure=np.stack(pressure),**{n:np.stack([z[n]for z in paths])for n in ['nav','cal','book']})
        seal(out,dict(count=len(rows),forward=0));print(checked(out))
if __name__=='__main__':run()

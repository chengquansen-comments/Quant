"""Build new-clock common-close inputs for J paper validation. Public market observations only."""
from .z8_jf_inputs_r2 import *
from . import z8_reversal_inputs as arc,z8_confirm_prices as six,z3_decision_clock as clock,z8_durable_watch as legacy
from . import z8_pctexit_run as pc,z8_style355_run as style0,z8_confirm_core as extension
from datetime import timedelta
from functools import lru_cache
import csv
JF=R0=home.with_name('z8-jforward_20261225')
WARM='2026-12-24'
UTC=timezone.utc
stamp=lambda d:int(datetime.fromisoformat(d).replace(tzinfo=UTC).timestamp())
def require(ok,reason):
    if not ok:raise ValueError(reason)
def web(url,p):
    if p.exists():return p.read_bytes()
    for i in range(4):
        try:
            with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=12)as res:b=res.read()
            json.loads(b)
            return b
        except (OSError,ValueError):
            if i==3:raise
            time.sleep(1)
def market_day(day):
    close,cut,dec=clock.times(day)
    require(int(time.time()*1000)>=dec,'incomplete session')
    folder=JF/'public'/day;folder.mkdir(exist_ok=True,parents=True)
    cal=locally(six.sessions,DAYS=(day,))()
    def pull(s):
        if s in six.ASSETS[:4]:
            p=folder/(s+'.json')
            url=f'https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1={stamp(day)}&period2={stamp(day)+86400}&interval=1d&events=div%2Csplits'
            raw=web(url,p)
            val=locally(six.parse,DAYS=(day,))(p.name,raw,cal)[day]
            if not p.exists():atomic_write(p,raw)
            return val
        vals=[]
        for name,t in zip(('open','close'),[cal[day][0],close-60000]):
            p=folder/f'{s}-{day}-{name}.json'
            url=f'https://fapi.binance.com/fapi/v1/klines?symbol={s}USDT&interval=1m&startTime={t}&endTime={t+59999}&limit=1'
            raw=web(url,p)
            val=six.parse(p.name,raw,cal)
            if not p.exists():atomic_write(p,raw)
            vals.append(val)
        return vals
    with ThreadPoolExecutor(4)as pool:a=np.asarray(list(pool.map(pull,six.ASSETS)))
    require(a.shape==(6,2) and np.isfinite(a).all() and a.min()>0,'bad quote')
    return dict(day=day,op=a[:,0].tolist(),cl=a[:,1].tolist(),hashes={p.name:digest(p)for p in sorted(folder.glob('*.json'))})
def series(tail):
    with np.load(du.panel.out/'main.npz')as z,np.load(six.OUT/'prices.npz')as a:
        prefix=z['dates'].tolist()+a['days'].tolist()
        px=np.vstack([z['px'],a['cl'],[q['cl']for q in tail]])
    days=prefix+[q['day']for q in tail]
    require(days[-len(tail)]==WARM,'missing warmup')
    return du.parent.signals(px,days,1.)[0][195][-len(tail):]
def daily_dir(day):
    return arc.ROOT/('z3-dual-inputs_'+(date.fromisoformat(day)+timedelta(days=1)).strftime('%Y%m%d'))
def current_raw(day):
    if day==WARM:
        return data(arc.out,'legs'),{c:data(arc.out,c+'_raw')for c in cost},read_json(arc.d/'prices.json')
    directory=daily_dir(day)
    folder=arc.snap.parent
    options=[p for p in sorted(folder.glob(day.replace('-','')+'T*_weights'))if (p/'state.json').exists()]
    require(len(options)>0,'missing JM8 snapshot')
    raw=inspect.getsource(arc.extract)
    raw=raw.replace("last='2026-12-24'","last=target_day").replace("kwargs['END']='2026-12-25'","kwargs['END']=next_day")
    raw=raw.replace(next(line for line in raw.splitlines()if line.strip().startswith('snap=Path(')),'    snap=selected_snapshot')
    ns=dict(vars(arc),d=directory,target_day=day,next_day=str(date.fromisoformat(day)+timedelta(days=1)),selected_snapshot=options[-1])
    exec(compile(raw,'<frozen J projection>','exec'),ns)
    legs,source0,_=ns['extract']()
    return legs,source0,read_json(directory/'prices.json')
def frames(day):
    result={c:data(arc.out,c+'_frames') for c in cost}
    model=clock.model;states=read_json(model.HOME/'checkpoint.json')['states'];table=model.g.tiers()
    files=[f for f in sorted((model.HOME/'closes').glob('*.json')) if f.stem<WARM]+[f for f in sorted(clock.HOME.glob('????-??-??.json')) if f.stem<=day]
    for file in files:
        row=read_json(file)
        for c in cost:
            q=row['inputs'][c];u0=states[c];tilt=np.array(u0['tilt'])
            out=model.advance(u0,dict(q,close=q.get('decision_ms',q['close'])),table,model.x.Z1.FEES[c])
            require(out==row['outputs'][c],'unverified official output')
            if file.stem<=WARM:continue
            require(q['previous']==result[c][-1]['day'],'clock gap')
            scale=out['budget']*q['share'][0]*1.05*(1.+tilt)*np.array(out['permitted'][:4])
            np.testing.assert_allclose(np.array(q['protected'])*scale,out['target'][:4],atol=1.e-10)
            current=dict(day=file.stem,cut=file.stem)
            for key,values in [('base',q['protected']),('scale',scale),('final',out['target'][:4])]:
                current.update({key+k:v for k,v in zip('BESH',values)})
            result[c].append(current)
    assert all(result[c][-1]['day']==day for c in cost)
    return result
def crypto(day):
    F=frames(day);legs,raw,prices=current_raw(day)
    A={(q['day'],q['name']):q for q in legs}
    P={s:{d:v[0]for d,v in q.items()if d<=day}for s,q in prices.items()}
    require(all(max(q)==day for q in P.values()),'wrong price cutoff')
    params=pc.cfg[style0.old314]
    features=pc.rule.panel(A,prices,pc.events0.syms,params['n'])
    out={}
    for c in cost:
        f=F[c];cuts=[q['cut']for q in f];R={v['day']:v for v in raw[c]}
        donors={k:pc.calc.targets(f,A,R,prices,pc.priorV.cfg[v]) for k,v in [('step',pc.priorV.stage),('hold',pc.priorV.hold)]}
        orig=np.array([[float(q['final'+s])for s in 'BESH']for q in f])
        parent=pc.rule.make(f,A,pc.events0.syms,features,donors,orig,params)[0]
        score=style0.logic.build(P,cuts,style0.diagnostic.syms,style0.params[style])[0]
        target=style0.alloc.generate(np.pad(parent,((0,0),(0,3))),score,'redirect',.35)[:,:4]
        with np.load(home/f'{c}_targets.npz')as z:
            old=z['targets'][z['keys'].tolist().index('dyn25')]
            np.testing.assert_allclose(target[:len(old)],old[:,:4],rtol=0,atol=1.e-10)
        out[c]={q['day']:w.tolist()for q,w in zip(f,target)if q['day']>=WARM}
    return out
if __name__=='__main__':
    assert clock.review()['outputs']['main']['day']==WARM
    m=market_day(WARM);print('third',m['day'],len(m['hashes']),flush=True)
    print('195',series([m])[-1][0],crypto(WARM))

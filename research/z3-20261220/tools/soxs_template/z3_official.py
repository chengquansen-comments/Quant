"""Z3.73-20 official read-only portfolio review. No trading interface."""
from . import z3_no_short_oracle as o,z3_no_short_readiness as ready,z3_factorial77 as f,z3_factorial77_audit as audit
from .z3_no_short_oracle import initial,verify_frame,g,SEED,x,s,d,src,read_json,build_frames,catalog_lock
from . import z2_review_orders as quotes
from tools.data_center.storage import atomic_write,canonical
from pathlib import Path
import json,sys,numpy as np
REG=quotes.REGISTRY
ACTIVE=REG/'active_z3.json'
RECORD=REG/'Z3.73-20-v0.1.0.json'
HOME=f.ROOT/'z3-73-20-official_20261220'
digest=quotes.digest
def require(test):
    if not test:raise ValueError('Z3.73-20 verification failed')
def advance(state,f,table,fee):
    verify_frame(state,f)
    i=state['count']
    signed=np.asarray(f['position'])
    factors=np.repeat(f['share'],4)
    if i:
        state['crypto']=(state['crypto']+[f['crypto_return']])[-252:]
        state['pnl']=(state['pnl']+[f['part'][:4]])[-60:]
    def downside(v):return np.sqrt(np.mean(np.minimum(0.,v)**2))
    a=downside(state['crypto']);b=downside(state['crypto'][-21:])
    target=.60*np.clip(2*(a-b)/max(a+b,1e-12),-1,1)
    mult=state['mult']
    next_mult=mult+np.clip(1+target-mult,-.05,.05)
    raw_next=next_mult
    mult=min(mult,1.2)
    next_mult=min(next_mult,1.2)
    tilt=np.array(state['tilt'])
    next_tilt=np.zeros(4)
    if i>=60:
        pnl=np.array(state['pnl'])
        exposure=abs(signed[:4]).sum(axis=1)*factors[:4]
        live=(exposure>1e-9)&((abs(pnl)>1e-10).sum(axis=0)>=10)
        if live.sum()>=2:
            v=pnl[-20:,live]
            rank=np.tanh(v.sum(axis=0)/np.maximum(np.linalg.norm(v,axis=0),1e-12))
            delta=rank-np.average(rank,weights=exposure[live])
            next_tilt[live]=.30*delta/max(1.,max(abs(delta)))
    coeff=np.r_[mult*(1+tilt),np.ones(4)]
    current=((coeff*factors)@signed)*1.05
    forecast=np.array(f['plan'])*1.05
    forecast[:4]*=next_mult*(1+next_tilt)
    forecast[4:]+=current[4:]
    def overlap(h,w):return np.where(h*w>0,np.sign(w)*np.minimum(abs(w),abs(h)),0.)
    def risk(w):return g.stress(w[None],g.SEVERE,SEED,table)[0]
    proposed=risk(forecast)
    change=max(0.,proposed-risk(overlap(current,forecast)))
    state['moves']=(state['moves']+[float(change)])[-20:]
    pressure=max(risk(current),proposed)+np.sqrt(np.mean(np.square(state['moves'])))
    shrink=1-state['limiter']
    limiter=1-np.clip(np.clip(pressure-.85,0,.20),max(0,shrink-.05),shrink+.10)
    scale=np.array(state['allow'])
    w=current*scale
    base=overlap(np.array(state['prior']),w)
    w=base+state['limiter']*(w-base)
    scale=np.divide(w,current,out=scale.copy(),where=abs(current)>1e-12)
    keep=overlap(w,forecast)
    new=keep+np.clip((.90-proposed)/.05,0,1)*(forecast-keep)
    if risk(keep)>.95:new=g.guard(keep[None],keep[None],'both',.90,SEED,table)[1][0]
    restore=np.sign(forecast)*np.minimum(np.maximum(abs(new)-abs(keep),0),(1-scale)*abs(current))*(w*forecast>=0)
    if abs(restore).sum()>.05:new-=restore*(1-.05/abs(restore).sum())
    allow=np.divide(new,forecast,out=np.ones(7),where=abs(forecast)>1e-12)
    state.update(count=i+1,day=f['day'],tilt=next_tilt.tolist(),mult=float(raw_next),
                 allow=allow.tolist(),prior=w.tolist(),limiter=float(limiter))
    final=w.copy()
    final[:4]=np.asarray(f['protected'])*f['share'][0]*1.05*mult*(1+tilt)*scale[:4]
    if not np.isfinite(final).all() or np.any(final[:4]<0):
        raise ValueError('invalid or negative crypto target')
    return dict(day=f['day'],budget=mult,target=final.tolist(),permitted=scale.tolist())



def promote():
    quotes.verify_model()
    require(not ACTIVE.exists() and not RECORD.exists())
    frozen=read_json(f.RUN/'ledger.json')
    dates=frozen['dates']
    files=[Path(__file__),Path(o.__file__),Path(ready.__file__),Path(g.__file__),Path(quotes.__file__),g.TIERS,quotes.ACTIVE,REG/'active_z2.json',REG/'Z2-v1.3.0.json']
    for folder in (f.RUN,audit.OUT,f.marg.RUN,s.RUN,s.shared.SOURCE,src.TARGETS):
        f.z.pool.shared.old.verified(folder)
        files.extend([folder/'results.json',folder/'protocol.json',folder/'ledger.json'])
    old=read_json(s.OLD);ext=read_json(s.TAIL)['scenario']
    raw=read_json(s.shared.SOURCE/'ledger.json')
    marks=read_json(d.inp.PANEL);signals=read_json(src.align.SIGNAL)
    files.extend([s.OLD,s.TAIL,d.inp.PANEL,src.align.SIGNAL])
    clock=x.PH.F.schedule(dates[0],dates[-1])
    table=g.tiers()
    states={};outputs={};errors={}
    tail=f.ROOT/'z3-dual-inputs_20261220'/'complete.json'
    files.append(tail)
    for cost,b in read_json(s.RUN/'ledger.json').items():
        plan=g.p.intentions(b,cost,old[cost],ext[cost])
        state,frames=build_frames(cost,b,raw[cost],plan,marks,signals[cost],clock)
        require(dates==b['dates'])
        diff=0.
        for i,frame in enumerate(frames):
            if i%63==0:state=json.loads(json.dumps(state))
            a=advance(state,frame,table,x.Z1.FEES[cost])
            diff=max(diff,float(np.max(abs(np.array(a['target'])-frozen['targets'][cost][f.FULL][i]))))
        require(diff<1e-9)
        errors[cost]=diff
        for row in read_json(tail)[cost]:
            frame=row['frame']
            ready.check_packet(frame,state['day'])
            a=advance(state,frame,table,x.Z1.FEES[cost])
        states[cost]=state;outputs[cost]=a
        print(cost,len(frames),diff,a['day'],flush=True)
    require(len(states)==2 and all(s['day']=='2026-12-18' for s in states.values()))
    HOME.mkdir(exist_ok=True)
    checkpoint=HOME/'checkpoint.json'
    atomic_write(checkpoint,canonical(dict(states=states,outputs=outputs)))
    files.append(checkpoint)
    config=dict(id='z3',version='0.1.0',strategy=f.FULL,name='Z3.73-20 加密与半导体低频组合',
      status='USER_DESIGNATED_OFFICIAL_READ_ONLY',selected_on='2026-12-20',research_only=True,orders_enabled=False,read_only=True,
      entry_point='tools.soxs_template.z3_official',baseline='z2@1.3.0',rollback=read_json(REG/'active_z2.json'),
      parameters=dict(warmup=252,base_scale=1.05,crypto_downside=[21,252],raw_budget=[.4,1.6],applied_cap=1.2,daily_raw_step=.05,
        crypto_trend=.30,independent_btc_short=False,margin_guard=.85,guard_reference_usdt=SEED,
        clock='纽约共同日收盘决策，下一共同收盘预算生效，按北京时间08时只读报价'),
      execution_source=read_json(quotes.ACTIVE)['id'],validation=dict(standard='z2-robustness@1.0.0',passed=False,forward='pending',pbo=read_json(audit.OUT/'results.json')['pbo']['8']['pbo'],max_target_error=errors,through=dates[-1],sessions=len(dates)),
      evidence={p.relative_to(quotes.REPO).as_posix():digest(p) for p in files})
    with catalog_lock(REG):
        require(not ACTIVE.exists())
        ready.put_new(RECORD,config)
        atomic_write(ACTIVE,canonical(dict(id='z3',strategy=f.FULL,version=config['version'],record=RECORD.name,sha256=digest(RECORD),orders_enabled=False,read_only=True)))
def review(packet=None):
    with catalog_lock(REG):
        pointer=read_json(ACTIVE)
        require(pointer['record']==RECORD.name and pointer['sha256']==digest(RECORD) and pointer['strategy']==f.FULL and not pointer['orders_enabled'])
        reg=read_json(RECORD)
        require(reg['strategy']==f.FULL and reg['read_only'] and not reg['orders_enabled'])
        for name,h in reg['evidence'].items():require(digest(quotes.REPO/name)==h)
        prior=HOME/'checkpoint.json'
        data=read_json(prior);states=data['states'];outputs=data['outputs']
        table=g.tiers()
        folder=HOME/'closes'
        def apply(inputs):
            require(set(inputs)==set(states))
            require(len({v['day'] for v in inputs.values()})==1)
            for c,state in states.items():
                frame=inputs[c]
                ready.check_packet(frame,state['day'])
                require(frame['close']<=quotes.datetime.now(quotes.UTC).timestamp()*1000)
                outputs[c]=advance(state,frame,table,x.Z1.FEES[c])
        for path in sorted(folder.glob('*.json')):
            row=read_json(path)
            require(row['parent']==digest(prior))
            apply(row['inputs'])
            require(row['outputs']==outputs and path.stem==states['main']['day'])
            prior=path
        if packet:
            batch=read_json(Path(packet))
            require(batch['strategy']==f.FULL)
            apply(batch['inputs'])
            ready.put_new(folder/(states['main']['day']+'.json'),dict(parent=digest(prior),inputs=batch['inputs'],outputs=outputs))
        return dict(strategy=f.FULL,orders_enabled=False,outputs=outputs)
if __name__=='__main__':
    if sys.argv[1:]==['promote']:promote()
    print(json.dumps(review(sys.argv[2] if len(sys.argv)==3 and sys.argv[1]=='append' else None)))


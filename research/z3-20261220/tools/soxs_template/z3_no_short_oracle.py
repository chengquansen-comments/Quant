"""Independent, one-close-at-a-time read-only oracle for Z3.51-no-short. No execution API."""
import json
from datetime import date,timedelta
from pathlib import Path
import numpy as np
from . import z3_no_short_gate as check
from .z3_no_short_gate import OFF
from .z3_b60_oracle_v2 import build_frames
from .z3_b60_qualification import p,g,s,d,x,z,HIGH,SEED,ROOT,src,read_json,catalog_lock
from tools.data_center.storage import atomic_write

RUN=ROOT/'z3-no-short-oracle_20261220'


def initial(logret):
    assert len(logret)==252
    return dict(count=0,day='',crypto=list(logret),pnl=[],moves=[],mult=1.,tilt=[0.]*4,
                allow=[1.]*7,prior=[0.]*7,limiter=1.)


def verify_frame(state,frame):
    if frame['day']<=state['day'] or state['day']!=frame['previous']:
        raise ValueError('missing, repeated or out-of-order close')
    if frame['crypto_cut']>frame['close'] or frame['close']-frame['crypto_cut']>=86400000:
        raise ValueError('wrong crypto cutoff')
    if len(frame['share'])!=2 or abs(sum(frame['share'])-1)>1e-8 or min(frame['share'])<0:
        raise ValueError('invalid shares')
    json.dumps([state,frame],allow_nan=False)
    if min(frame['protected'])<0 or min(frame['plan'][:4])<0:raise ValueError('negative crypto plan')
    if np.shape(frame['position'])!=(8,7) or len(frame['protected'])!=4:
        raise ValueError('missing component')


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
    state.update(count=i+1,day=f['day'],tilt=next_tilt.tolist(),mult=float(next_mult),
                 allow=allow.tolist(),prior=w.tolist(),limiter=float(limiter))
    final=w.copy()
    final[:4]=np.asarray(f['protected'])*f['share'][0]*1.05*mult*(1+tilt)*scale[:4]
    if not np.isfinite(final).all() or np.any(final[:4]<0):
        raise ValueError('invalid or negative crypto target')
    return dict(day=f['day'],budget=mult,target=final.tolist(),permitted=scale.tolist())


def run():
    source=read_json(src.TARGETS/'ledger.json')
    dates=source['dates']
    proto=dict(strategy_id='z3-no-short-oracle',strategy_version='0.1.0',baseline=OFF,variants=[OFF],capital=SEED,costs=x.Z1.FEES,
        windows=[dates[0],dates[-1]],parameters=dict(restart_every=63,tolerance=1e-9),
        execution='冻结输入逐日单向递推，下一共同收盘预算。无交易接口，无在线行情。',
        scoring='全部目标、风险系数以及重启后的输出按绝对误差1e-9逐项检查。拒绝乱序、缺字段和未来加密日线。',
        data_visibility=dict(sources={f.name:z.pool.shared.old.verified(f) for f in (src.TARGETS,s.RUN,s.shared.SOURCE,check.RUN)},script=x.Z1.digest(Path(__file__))))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',proto)
        old=read_json(s.OLD);ext=read_json(s.TAIL)['scenario']
        raw=read_json(s.shared.SOURCE/'ledger.json')
        marks=read_json(d.inp.PANEL);signals=read_json(src.align.SIGNAL)
        clock=x.PH.F.schedule(dates[0],dates[-1])
        table=g.tiers()
        stats={};paths={}
        lines=['# Z3.51-no-short@0.1.0 逐日递推核验','','|成本|共同收盘|七腿目标最大误差|重启|异常拒绝|','|---|---:|---:|---:|---:|']
        for cost,b in read_json(s.RUN/'ledger.json').items():
            plan=g.p.intentions(b,cost,old[cost],ext[cost])
            state,frames=build_frames(cost,b,raw[cost],plan,marks,signals[cost],clock)
            mirror=json.loads(json.dumps(state))
            restart=errors=0;rows=[];maxerr=0.
            t=source['paths'][cost][HIGH]
            reference=read_json(check.RUN/'ledger.json')['targets'][cost]
            for i,f in enumerate(frames):
                if i%63==0 and i:
                    mirror=json.loads(json.dumps(mirror))
                    restart+=1
                a=advance(state,f,table,x.Z1.FEES[cost])
                alt=advance(mirror,f,table,x.Z1.FEES[cost])
                assert a==alt
                maxerr=max(maxerr,float(np.max(abs(np.array(a['target'])-reference[i]))))
                assert abs(t['mult'][i]-a['budget'])<1e-9
                rows.append(a)
            for f in (frames[-1],frames[-1]|dict(day='2100-01-02',previous=state['day'],crypto_cut=frames[-1]['close']+1),
                      frames[-1]|dict(day='2100-01-02',previous=state['day'],share=[.3,.4])):
                try:verify_frame(state,f)
                except ValueError:errors+=1
            assert errors==3 and maxerr<1e-9
            print(cost,maxerr,flush=True)
            stats[cost]=dict(max_target_error=maxerr,restarts=restart,rejected=errors,passed=maxerr<1e-9)
            paths[cost]=dict(outputs=rows,checkpoint=state)
            lines.append(f"|{cost}|{len(rows)}|{maxerr:.3g}|{restart}|{errors}|")
        d.save(RUN,proto,dict(results=stats),paths,lines)


if __name__=='__main__':run()


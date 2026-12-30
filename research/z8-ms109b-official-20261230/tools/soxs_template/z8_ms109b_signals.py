"""Public market signal audit only. Cannot construct order or portfolio state."""
from .z8_ms109b_official import check,DATA,ID,read_json,write_frozen,digest
from .z8_jlr96_review import precheck,clock,account
from datetime import date,timedelta
import inspect,json
import numpy as np
from pathlib import Path
from unittest.mock import patch
def collect():
    from tools.soxs_template import z8_mta_run as a,z8_msy_next as plan,z8_msz_daily as sig,z8_reversal_inputs as arc,z8_mta_neighbor as old
    from . import z8_jf_data as jf
    from .z8_msz_capital import winner
    day=clock.latest(account.now())
    check(__debug__ and precheck()['outputs']['main']['day']==day,'缺少已完成共同日')
    p=arc.ROOT/('z3-dual-inputs_'+(date.fromisoformat(day)+timedelta(days=1)).strftime('%Y%m%d'))
    snap=sorted(arc.snap.parent.glob(day.replace('-','')+'T*_weights'))[-1]
    code=inspect.getsource(arc.extract).split('    H=model.HYPE')[0]+'    return cfg,bars\n'
    code=code.replace("last='2026-12-24'","last=target_day").replace("kwargs['END']='2026-12-25'","kwargs['END']=next_day")
    code=code.replace(next(line for line in code.splitlines()if line.strip().startswith('snap=Path(')),'    snap=selected_snapshot')
    ns=dict(vars(arc),d=p,target_day=day,next_day=str(date.fromisoformat(day)+timedelta(days=1)),selected_snapshot=snap)
    exec(compile(code,'<day inputs>','exec'),ns)
    px,off=a.rt.panel();check(any(d.startswith(day[:7]) for d in a.rt.ds),"本月缺四标的独立月选行情");ix=next(i for i,d in enumerate(a.rt.ds)if d.startswith(day[:7]))
    cfg,bars=ns['extract']()
    ig=cfg['integrated'];tape=cfg['tape']
    floors={str(t):v for t,v in ig.anchors.levels(tape)[ig.sizing.QUANTILE].items()if v is not None and np.isfinite(v)}
    tape=[[str(d),*v]for d,*v in tape if str(d)<=day];members=[[[str(d),*v]for d,*v in rows if str(d)<=day] for rows in [cfg['daily'][s]for s in a.j.t.assets[:2]]+[bars]]
    state,btc,feed=sig.inputs(tape,floors,members)
    ds,opens=a.h.clocks(False);ds=[d for d in sorted(state) if ds[0]<=d<=day]
    out=dict(sig.decisions(ds,state,btc,feed,opens,tilt=False,pool='step'))
    for c in ('main','stress'):
     x=a.j.t.make(c,{d:(v,)for d,v in out.items()},982)
     y=plan.pack(c)['no03B']
     np.testing.assert_array_equal(x,y)
     with np.load(old.W1/('normal-'+c+'.npz')) as frozen:
         assert np.max(abs(frozen['goal'][982:,:4])-abs(y[982:1300])*1.075*1.15)<1.e-10
    check(tape[-1][0]==ds[-1]==day and all(r[-1][0]==day for r in members),'日线不完整')
    frames=jf.frames(day)['main']
    goals=read_json(p/'main.json')['goals']
    current=[]
    for r in frames[-2:]:
        d=r['cut']
        check(d==r['day']and d in out and d in goals,'上游未对齐')
        scales=np.array([float(r['scale'+k])for k in 'BESH'])
        prior=np.array([goals[d].get(s+'USDT',0.)for s in ('BTC','ETH','SOL','HYPE')])
        # Only bound the upstream invested fraction by one. Do not substitute any other strategy's targets.
        application=out[d]*np.r_[scales[0],np.repeat(min(scales[1:]),3)]
        ratios=np.divide([r['base'+k]for k in 'BESH'],prior,out=np.ones(4),where=prior>0)
        current.append(dict(day=d,mode=state[d]['mode'],raw=out[d].tolist(),scales=scales.tolist(),
          upstream_unit_match=bool(np.allclose(ratios,1.,atol=1.e-10,rtol=1.e-10)),maximum_before_reserve=application.tolist(),
          maximum_after_boost=(application*1.075*1.15).tolist()))
    check(current[-1]['day']==day,'日期缺口')
    returns=px[off+ix,:4]/px[off+ix-105,:4]-1
    idx=winner(px[off+ix-105],px[off+ix])
    result=dict(strategy=ID,day=day,session=clock.times(day),crypto=current,history_rows=1301,history_max_error=0,
        third=dict(month=a.rt.ds[ix],scores=returns.tolist(),slot=a.rt.assets[idx]if idx>=0 else 'CASH'),
        source=digest(clock.HOME/(day+'.json')),signal_only=True,account_target_verified=False,orders_enabled=False)
    file=DATA/'private'/'ms109b'/('signals-'+day+'.json')
    file.parent.mkdir(parents=True,exist_ok=True)
    write_frozen(file,result)
    return result
if __name__=='__main__':print(json.dumps(collect(),ensure_ascii=False))

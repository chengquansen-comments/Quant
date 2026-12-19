"""Remove each complete pressure cluster with other adjustments in force."""
import numpy as np
from . import z3_urgency as q
from .z3_urgency import inp,p,g,z,x,s,read_json,catalog_lock,Path,atomic_write,SEED,TABLE,c

RUN=inp.ROOT/'z3-urgency-groups_20261219'
SOURCE=inp.ROOT/'z3-urgency-expanded_20261219'


def run():
    parent=read_json(SOURCE/'protocol.json')
    verified=z.pool.shared.old.verified(SOURCE)
    variants=[k for k in q.CASES if k[3:5] in ('30','33') and 'r50' in k]
    protocol=dict(parent,strategy_id='z3-urgency-groups',variants={k:q.CASES[k] for k in variants},
        scoring='补充反证。各成本原20压力预警日间隔五空日以内合成事件，逐段关闭偏离调整重跑，对照原20。额外将各段末尾延长五轮以捕获余量。',
        data_visibility=dict(parent=verified,script=x.Z1.digest(Path(__file__))))
    RUN.mkdir(exist_ok=True)
    with catalog_lock(RUN):
        p.jm8_v11.write_frozen(RUN/'protocol.json',protocol)
        original=read_json(SOURCE/'ledger.json')
        dates=original['dates']
        all_dates=read_json(inp.PANEL)['dates']
        sl=slice(all_dates.index(dates[0]),all_dates.index(dates[-1])+1)
        mins=q.tape.history(dates)
        old=read_json(s.OLD);ext=read_json(s.TAIL)['scenario']
        out={}
        rows=['# Z3.30、Z3.33 完整高压段剔除 v0.1.0','','|版本|成本|取消起日|预警末日|后延轮数|相对20终值|减仓覆盖|','|---|---|---|---|---:|---:|---:|']
        for cost,b in read_json(s.RUN/'ledger.json').items():
            ctx=g.reconstruct(b,cost,old[cost],ext[cost],1)
            w=(p.replay(b,ctx,TABLE,SEED,c.STD)[1][sl],(np.array(b['returns'])[:,1]*np.asarray(b['shares'])[:-1,1]*1.05)[sl][:-1])
            baseline=original['paths'][cost][q.OLD]['normal']
            ix=np.flatnonzero(np.array(baseline['flags'])[:,0])
            out[cost]=[]
            for seg in np.split(ix,np.where(np.diff(ix)>6)[0]+1):
                if not len(seg):continue
                i,j=int(seg[0]),int(seg[-1])
                for k in variants:
                    for plus in (0,5):
                        a,book=q.native(mins,w,k,cost,'normal',skip=(i,j+1+plus))
                        rel=book['nav'][-1]/baseline['nav'][-1]-1
                        out[cost].append(dict(key=k,start=dates[i],last=dates[j],plus=plus,relative=rel,summary=a,nav=book['nav']))
                        rows.append(f"|{k}|{cost}|{dates[i]}|{dates[j]}|{plus}|{rel:+.3%}|{a['exit']['coverage']:.2%}|")
        atomic_write(RUN/'report.md',('\n'.join(rows)+'\n').encode())
        p.jm8_v11.write_frozen(RUN/'results.json',dict(strategy_id=protocol['strategy_id'],strategy_version='0.1.0',protocol_sha256=x.Z1.digest(RUN/'protocol.json'),artifacts_sha256={'report.md':x.Z1.digest(RUN/'report.md')},results=out))


if __name__=='__main__':
    run()


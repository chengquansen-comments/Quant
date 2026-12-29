"""C-TREND 最终持仓约束更正，独立复核。"""
import run_six as s
import json,hashlib,argparse
from pathlib import Path
import numpy as np,pandas as pd
def main(out):
    assert hashlib.sha256((s.root/'duration_note.md').read_bytes()).hexdigest()=='c8fd678e36f766494f91cd9e75cf7c580e51009e54e0de8469aec262a15b18e4'
    s.initialize();a=s.a
    src=s.read('evidence/targets.csv')
    old=src[src.key=='C-TREND'].reset_index(drop=True)
    ref=src[src.key=='C-CASH'].reset_index(drop=True)
    out.mkdir(parents=True,exist_ok=True)
    target=[];details=[];prior=0
    for i,t in enumerate(a.marks):
        b=s.base['FULL'][i].copy();v=b[1:3].copy()
        lim,B,y=s.bond(i,False)
        portion=min(lim,.5 if prior else .25)
        prior=portion
        freed=b[2]*portion*.5;b[1]+=freed;b[2]-=2*freed
        sat=s.trend(i)
        orig=s.record(i,b+freed*sat)
        assert max(abs(orig[:7]-old[s.sy].values[i]))<1e-10
        cancel=freed*(sat[1]+sat[2])
        sat[1:3]=0
        row=s.record(i,b+freed*sat)
        k=row[1:3]
        assert np.max(abs(k-ref[['TLT','IEF']].values[i]))<1e-10
        assert abs((k-v)@[2.,1.])<1e-10
        assert k@B@k<=1.05**2*(v@B@v)+1e-12
        if freed>0:assert k@y>=.90*(v@y)-1e-10
        target.append(row)
        details.append(dict(signal=s.dates[i],released=freed,cancelled=cancel,**dict(zip(s.sy,row[:7])),raw_DBC=row[7],rc=row[8],limit=row[9],
             old_duration_gap=(orig[1:3]-v)@[2.,1.],duration_gap=(k-v)@[2.,1.],old_vol_ratio=np.sqrt(orig[1:3]@B@orig[1:3]/(v@B@v)),vol_ratio=np.sqrt(k@B@k/(v@B@v))))
    goal=np.stack(target);normal={};returns={'date':a.dates};stats=[]
    for mode,cost in a.costs.items():
        val,orders,err=a.replay(goal,mode,normal)
        r=a.changes(val);returns[mode]=r
        stats.append(dict(version='R6-CT@1.0.1',mode=mode,bps=cost,balance_error=err,**a.risk(r,a.win['全期'])))
        if mode=='regular':
            book={t:(goal[i,:6],goal[i,7])for i,t in enumerate(a.marks)}
            ledger,_,_=a.core.replay('fund',book,a.start,a.days,a.op,a.cl,a.guard)
            assert abs(val[:,0]-np.array([l['nav']for l in ledger])).max()<1e-5
            pd.DataFrame(val,columns=['nav','turnover','fee']+s.sy+['pnl_'+k for k in s.sy]).assign(date=a.dates).to_csv(out/'ledger.csv.gz',index=False,compression={'method':'gzip','mtime':0})
            pd.DataFrame(orders,columns=['signal','execution','monthly','turnover_usd','fee']+s.sy).to_csv(out/'orders.csv',index=False)
    for name,z in [('targets',details),('metrics',stats),('returns',returns)]:
        pd.DataFrame(z).to_csv(out/(name+'.csv'),index=False)
    print('guarded 222 months',sum(r['cancelled']>1.e-10 for r in details),'cancelled',stats[0])
if __name__=='__main__':
    c=argparse.ArgumentParser();c.add_argument('--out',type=Path,default=s.root/'replay_fixed')
    main(c.parse_args().out)


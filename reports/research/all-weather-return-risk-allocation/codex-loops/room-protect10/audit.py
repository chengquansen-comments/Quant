"""独立检查保护资产去向、转移前资金和每日时间，生成真实回放对账。"""
from pathlib import Path
from datetime import date
import argparse,json,hashlib
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parent
sy=['SPY','TLT','IEF','GLD','DBC','QQQ','BIL']
def read(path):return pd.read_csv(path,float_precision='round_trip')
def main(out):
    px=read(ROOT/'parent/engine/data/etf_prices.csv')
    days=px.date.to_numpy();cl=px[['close_'+k for k in sy]].values
    r=cl[1:]/cl[:-1]-1
    refs=read(ROOT/'ref_targets.csv')
    f=refs[refs.key=='L02c']
    w=f[sy].values.copy();w[:,4]=f.raw_DBC.values
    indices=np.searchsorted(days,f.signal.values)
    transfers=read(out/'transfer.csv')
    limits=f.limit.to_numpy()
    marks=np.searchsorted(indices,np.arange(len(days)),side='right')-1
    co=read(out/'counterfactuals.csv')
    assert co.walk_error.max()<1.e-9 and len(co)==222*5
    target=read(out/'targets.csv')
    guard=px.close_DBC.rolling(20).mean()<px.close_DBC.rolling(120).mean()
    old=read(ROOT/'audit_before/transfer.csv')
    g=transfers[transfers.key=='P02'].reset_index(drop=True)
    prev=old[old.key=='P02'].reset_index(drop=True)
    assert g.signal.equals(prev.signal)
    diff=prev.sent-g.cash
    assert (g.sent<=g.capacity+1.e-9).all()
    v=pd.DataFrame(dict(signal=g.signal,previous=prev.sent,admissible=g.cash,corrected=g.sent))
    v[diff>1.e-9].to_csv(out/'funding_correction.csv',index=False)
    # Recreate the eligible clock and the pre-limit portfolio from original, pre-DBC monthly balances.
    worst=0.;breach=0
    for rec in g.itertuples():
        t=np.searchsorted(days,rec.signal);m=marks[t]
        q=w[m].copy()
        q[4]*=.5 if guard.iloc[t] else 1.
        q[6]=1-q[:6].sum()
        C=np.cov(r[t-210:t].T)
        C=.75*C+.25*np.diag(C.diagonal())
        def source(u):
            h=q.copy();h[[0,5]]*=u;h[6]=1-h[:6].sum()
            s=h*(C@h)
            return (s[0]+s[5])/s[:6].sum(),h
        l,h=0.,1.
        for _ in range(44):
            x=(l+h)/2
            if source(x)[0]<=limits[m]+1.e-10:l=x
            else:h=x
        y=source(l)[1]
        worst=max(worst,abs(y@C@y*252-rec.base_var))
        if rec.removed_var>rec.base_var+1.e-12:breach+=1
    assert worst<1.e-9
    for rec in transfers.itertuples():
        for sym in (rec.protected.split() if isinstance(rec.protected,str) else []):
            assert getattr(rec,'in_'+sym)<1.e-10
        assert rec.sent<=rec.cash+1e-9 and rec.cash<=rec.capacity+1e-9
        if rec.key!='P02c':assert rec.net_var_used<=rec.release_var+1e-12
    # No stock carry from hidden forward labels. Test the 2020 drawdown gates using the same reference.
    state=read(out/'states.csv.gz')
    nav=read(out/'nav.csv')
    for key,data in state.groupby('key'):
        y=np.r_[1.e5,nav[key].values[:-1]]
        assert abs(data.own_dd-(1-y/np.maximum.accumulate(y))).max()<1.e-9
    before=read(ROOT/'audit_before/selection.csv');after=read(out/'selection.csv')
    stats=read(out/'results.csv')
    summary=dict(targets=len(target),transfer_checks=len(transfers),variance_error=worst,nominal_exceeded=int((diff>1e-9).sum()),
        original_variance_rose_after_trim=breach,selection_changes=int((before.selected!=after.selected).sum()),
        original_higher_than_capacity=float(diff.max()),primary_goal_count=int(stats[(stats['mode']=='regular')&(stats.window=='full')].target.sum()))
    (out/'audit.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    print(summary)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,default=ROOT/'replay')
    main(ap.parse_args().out)


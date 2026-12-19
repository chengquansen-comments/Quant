"""Z3.69 and 71 conditional P&L evidence, not new selection."""
from .z3_budget_overlap import *
import json
from tools.data_center.storage import atomic_write
OUT=ROOT/'z3-overlap-attribution_20261220'

def build():
    z.pool.shared.old.verified(RUN)
    proto=read_json(RUN/'protocol.json')
    proto.update(strategy_id='z3-overlap-attribution',scoring='条件对数财富差按观察日分解，按原51和66定义共同样本。独立拆分交易费用和资金费。按底层留存和预算、趋势折减、篮子方向分层，收益期对应仓位决策至下一决策；非因果。')
    proto['data_visibility'].update(locked=digest(RUN/'results.json'),script=digest(Path(__file__)))
    OUT.mkdir(exist_ok=True)
    with catalog_lock(OUT):
        p.jm8_v11.write_frozen(OUT/'protocol.json',proto)
        l=read_json(RUN/'ledger.json')
        dates=l['dates']
        _,_,data=tape.load(dates)
        sig=read_json(qa.src.align.SIGNAL)
        panel=read_json(d.inp.PANEL)
        _,valid,h=features(panel)
        t=read_json(qa.src.TARGETS/'ledger.json')['paths']
        fees={};out={}
        lines=['# Z3.69 与 Z3.71 机会成本归因','','正式 '+BASE+'，无空头 '+OFF+'，趋势 '+SIX+'。相邻共同收盘间组合对数收益差，单位为对数百分点，含费用和滞后。只在同一分组内相加。','','|成本|版本|对照|分组|区间|篮子涨时差额|篮子跌时差额|合计|其中交易费|其中资金费|','|---|---|---|---|---:|---:|---:|---:|---:|---:|']
        for c,paths in l['paths'].items():
            m=layer(dates,sig[c])[:-1]
            b=np.array(l['budgets'][c][OFF][:-1]);f=np.array(l['budgets'][c][SIX][:-1])
            both=(m<1-1e-9)&(b<1-1e-9)
            trend=f<b-1e-9
            lift=np.array(l['budgets'][c][CENTERS[2]][:-1])-b
            masks={'全部':np.ones(len(b),bool),'趋势折减':trend,'无趋势折减':~trend,'双层收缩':both,'仅底层':(m<1-1e-9)&~both,'仅预算':(b<1-1e-9)&~both,'均未收缩':(m>=1-1e-9)&(b>=1-1e-9),'71预算提高':lift>1e-9,'71未提高':lift<=1e-9,'无HYPE':~valid,'有HYPE':valid}
            for key in ['双层收缩','趋势折减']:
                ids=np.flatnonzero(masks[key])
                after=np.zeros(len(b),bool)
                for i in ids:after[i+1:i+6]=True
                masks[key+'后五期']=after&~masks[key]
            pieces=fees[c]={};out[c]=[]
            for k in (*CTRL,*CENTERS,CROSS):
                ref=t[c][BASE if k==BASE else HIGH]
                v,w=engine.replay(data,dates,np.array(l['targets'][c][k]),np.array(ref['semi']),x.Z1.FEES[c],k,full=True)
                nav=np.array(w['nav'])
                np.testing.assert_allclose(nav,paths[k]['nav'],rtol=1e-10)
                ret=np.diff(nav)/nav[:-1]
                rows=w['ledger']
                idx=[i for i,q in enumerate(rows) if q[0] in dates]
                gross=np.array([[sum(q[7][:4]),q[8],q[9],q[10]] for q in rows])
                summed=np.diff(np.vstack((np.zeros(4),gross.cumsum(0)[idx])),axis=0)
                np.testing.assert_allclose(summed.sum(1),np.diff(nav),atol=1e-5)
                arr=summed/nav[:-1,None]*np.divide(np.log1p(ret),ret,out=np.ones_like(ret),where=abs(ret)>1e-12)[:,None]
                np.testing.assert_allclose(arr.sum(1),np.diff(np.log(nav)),atol=1e-9)
                pieces[k]=arr.tolist()
            for k,ctrl in [(SIX,OFF),(CENTERS[0],OFF),(CENTERS[0],SIX),(CENTERS[1],SIX),(CENTERS[2],OFF),(CROSS,SIX),(CENTERS[3],OFF)]:
                diff=np.array(pieces[k])-np.array(pieces[ctrl])
                delta=diff.sum(1)
                for name,mask in masks.items():
                    a=diff[mask].sum(0)
                    up=delta[mask&(h>0)].sum();down=delta[mask&(h<=0)].sum()
                    ids=np.flatnonzero(mask)
                    groups=[float(delta[seg].sum()) for seg in np.split(ids,np.flatnonzero(np.diff(ids)>1)+1) if len(seg)]
                    entry=dict(k=k,ctrl=ctrl,name=name,n=len(ids),up=float(up),down=float(down),net=float(a.sum()),parts=a.tolist(),groups=groups)
                    out[c].append(entry)
                    vals=[up,down,a.sum(),a[3],a[2]]
                    lines.append(f'|{c}|{k}|{ctrl}|{name}|{len(ids)}|'+''.join(f'{j:.3%}|' for j in vals))
                    if name in ['全部','趋势折减','双层收缩','71预算提高'] and k in [SIX,CENTERS[2],CROSS,CENTERS[0]]:print(c,k,ctrl,name,len(ids),[round(i*100,3) for i in vals],flush=True)
        d.save(OUT,proto,dict(results=out),dict(dates=dates,components=fees),lines)
if __name__=='__main__':build()

"""离线只读核验。以历史价格和冻结目标重新计算五档账户，不导入研究或交易引擎。"""
from pathlib import Path
from datetime import date
import argparse
import hashlib
import json

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
ASSETS = "SPY TLT IEF GLD DBC QQQ BIL".split()
BASE = ("ROOM", "FIRST", "FULL", "WALK")
MODES = ("regular", "low", "high", "shares", "weight")
FEES = np.array([10., 5., 20., 10., 10.]) / 10000
CAPITAL = 100000.
USD = 1.e-5
TOL = 2.e-9
HASH = {
    'parent/engine/data/etf_prices.csv': '1b8dcc92a3f2b816fe107ec9c3615974abc0649ea0598a57b30281f836570a7c',
    'anchors.csv': 'b79faac30c0df6b1d6b4580d46ca7c660d45e34685ee3525552c930213052acf',
    'anchor_returns.csv': '78f1e4923f2708aa90f1ca24122e6b5a5a6e5b0d75a7ee9de61b796b46f7ecf2',
}


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def match(x, y, msg, tol=TOL):
    np.testing.assert_allclose(x, y, rtol=0., atol=tol, equal_nan=False, err_msg=msg)


def read(p):
    return pd.read_csv(p, encoding='utf-8-sig', float_precision='round_trip')


def inspect_targets(tg, ids, ref, dates, close, indices, guard):
    """保护前、后资金等式、事前风险与原股票上限。"""
    r = close[1:] / close[:-1] - 1.
    histories = np.stack([r[t-210:t] for t in indices])
    mats = np.array([np.cov(x.T, ddof=1) for x in histories])
    sigma = .75*mats + .25*mats*np.eye(7)
    sig, exe = dates[indices], dates[indices+1]
    cap = ref.loc[ref.key=='ROOM', 'limit'].to_numpy()
    largest = 0.
    targets = []
    for k in ids:
        t = tg[tg.key==k]
        check(t.signal.tolist()==sig.tolist(), k+' 月末时点不一致')
        if 'execution' in t:
            check(t.execution.tolist()==exe.tolist(), k+' 次开盘时点不一致')
        w = t[ASSETS].to_numpy()
        raw = t.raw_DBC.to_numpy()
        check(np.isfinite(w).all() and w.min()>=-TOL and raw.min()>=-TOL, k+' 仓位非法')
        match(w.sum(1), 1., k+' 目标资金不守恒')
        check(max(w[:,0]+w[:,5])<=.65+TOL and max(w[:,1]+w[:,2])<=.65+TOL, k+' 股债合计超限')
        check(raw.max()<=.30+TOL and w[:,3].max()<=.30+TOL, k+' 商品或黄金超限')
        match(w[:,4], raw*np.where(guard[indices], .5, 1.), k+' 商品保护后仓位')
        check(np.min(w[:,6]+w[:,4]-raw)>=-TOL, k+' 占用商品恢复预留')
        var = w*np.einsum('mij,mj->mi', sigma, w)
        denom=var[:,:6].sum(1)
        check(np.all((denom>0)|(w[:,:6].sum(1)<1e-12)), k+' 风险分母非法')
        rc=np.divide(var[:,0]+var[:,5],denom,out=np.zeros(len(w)),where=denom>0)
        match(t.stock_rc, rc, k+' 股票风险占比')
        match(t.limit, cap, k+' 变更股票上限')
        largest=max(largest, float((rc-cap).max()))
        check(largest<=TOL, k+' 风险越界')
        if 'rc_SPY' in t:
            match(t[['rc_'+a for a in ASSETS]], var/var.sum(1)[:,None], k+' 七资产Euler')
        if 'vol' in t:
            match(t.vol, np.sqrt(var.sum(1)*252.), k+' 目标波动率')
        if k in BASE:
            cols = ASSETS+['raw_DBC', 'stock_rc', 'limit']
            match(t[cols], ref.loc[ref.key==k,cols], k+' 母本目标改变')
        targets.append(np.column_stack([w[:,:6],raw]))
    return np.stack(targets,axis=1), largest


def replay(w, marks, op, cl, guard):
    """五档并行。用各基金份额计价，短债也按基金份额结算。"""
    size = w.shape[1]
    n = len(op)-1
    count = len(MODES)
    book=np.zeros((count,size,7))
    book[:,:,6]=CAPITAL/cl[0,6]
    nav=np.empty((n+1,count,size))
    nav[0]=CAPITAL
    packets = {}
    fixed = {}
    month = {i:j for j,i in enumerate(marks)}
    event = set(np.flatnonzero(guard[1:]!=guard[:-1])+1) | set(marks)
    actual = np.zeros((n,size,7))
    fee = np.zeros((n,count,size))
    request = np.zeros((n,size),dtype=bool)
    for i in range(n+1):
        if i:
            # 每日先结算前收或更早发出的订单。不追溯修改信号。
            if i in packets:
                opening=op[i]
                for sl, plan, monthly, live in packets.pop(i):
                    prev=book[sl]*opening
                    desired = prev[:,:,:6].copy()
                    if monthly:
                        desired[:] = plan * opening[:6]
                    else:
                        desired[:,:,4] = np.where(live,plan*opening[4],prev[:,:,4])
                    # 延迟重算只使用成交前一收盘权益和原目标。
                    if sl.start==3:
                        last=nav[i-1,4]
                        if monthly:
                            desired[1]=last[:,None]*fixed[i]*opening[:6]/cl[i-1,:6]
                        else:
                            desired[1,:,4]=np.where(live,last*fixed[i]*opening[4]/cl[i-1,4],prev[1,:,4])
                    change=desired-prev[:,:,:6]
                    sell=(-change).clip(min=0).sum(2)
                    positive=change.clip(min=0)
                    buy=positive.sum(2)
                    # 双边计费等于两倍较大方向成交额乘费率。按两个现金不等式的交集求实际可买额。
                    pay=FEES[sl,None]*2
                    prior=prev[:,:,6]+sell
                    top=np.minimum(prior-pay*sell,prior/(1.+pay)).clip(min=0)
                    ratio=np.minimum(1.,np.divide(top,buy,out=np.ones_like(top),where=buy>0))
                    fill=change.clip(max=0)+positive*ratio[:,:,None]
                    gross=np.concatenate([fill,-fill.sum(2)[:,:,None]],axis=2)
                    paid=np.abs(gross).sum(2)*FEES[sl,None]
                    after=prev+gross
                    after[:,:,6]-=paid
                    check(after.min()>=-1.e-6,'交收后负仓')
                    book[sl]=np.maximum(0.,after)/opening
                    fee[i-1,sl]=paid
                    if sl.start==0:
                        actual[i-1]=gross[0]
                        request[i-1]=live
            nav[i]=(book*cl[i]).sum(2)
        if i not in event or i>=n:
            continue
        monthly=i in month
        if monthly:
            goals=w[month[i]]
            raw=goals[:,6]
            live=np.ones(size,dtype=bool)
            weight=goals[:,:6]
            units=nav[i,:3,:,None]*weight[None,:,:]/cl[i,:6]
            later=units[0]
            lagweight=weight
        else:
            live=raw>0
            value=book*cl[i]
            held=value[:,:,4]/nav[i]
            available=value[:,:,6]/nav[i]
            if guard[i]:
                target=np.minimum(held,.5*raw)
            else:
                room=np.minimum(np.minimum(raw-held,.30-held),available)
                target=held+room.clip(min=0.)
            units=nav[i,:3]*target[:3]/cl[i,4]
            later=nav[i,3]*target[3]/cl[i,4]
            lagweight=target[4]
        packets.setdefault(i+1,[]).append((slice(0,3),units,monthly,live))
        if i+2<=n:
            packets.setdefault(i+2,[]).append((slice(3,5),later,monthly,live))
            fixed[i+2]=lagweight
    return nav,actual,fee,request


def inspect_metrics(summary, days, rets, rf, ids, fee):
    windows={'full':np.ones(len(days),bool), 'since2014':days>='2014'}
    total=len(ids)*len(MODES)*len(windows)
    check(len(summary)==total, '场景数量不符')
    entries=summary.set_index(['key','mode','window'])
    check(entries.index.is_unique, '场景重复')
    for period,mask in windows.items():
        dates=days[mask]
        years=((date.fromisoformat(dates[-1])-date.fromisoformat(dates[0])).days+1)/365.2425
        x=rets[mask]
        z=np.concatenate([np.ones_like(x[:1]),(1+x).cumprod(0)],axis=0)
        excess=x-rf[mask,None,None]
        ann=z[-1]**(1/years)-1
        dd=(1.-z/np.maximum.accumulate(z,axis=0)).max(0)
        tail=-np.sort(x,axis=0)[:int(np.ceil(len(x)*.05))].mean(0)
        scale=excess.mean(0)*np.sqrt(252.)
        checks=dict(cagr=ann,max_drawdown=dd,daily_es95=tail,calmar=ann/dd,
                    sharpe=scale/excess.std(0,ddof=1),
                    sortino=scale/np.sqrt(np.mean(excess.clip(max=0)**2,axis=0)),
                    volatility=x.std(0,ddof=1)*np.sqrt(252.),return_total=z[-1]-1.)
        for j,m in enumerate(MODES):
            frame=entries.xs((m,period),level=['mode','window']).loc[ids]
            label=m+'/'+period
            for field,val in checks.items():
                if field in frame:
                    match(frame[field],val[j],label+' '+field)
            if 'bps' in frame:
                match(frame.bps,FEES[j]*10000,label+' 成本')
            if 'fee' in frame:
                match(frame.fee,fee[mask,j,:].sum(0),label+' 费用',USD)
            if 'fees' in frame:
                match(frame.fees,fee[mask,j,:].sum(0),label+' 费用',USD)
            if 'days' in frame:
                match(frame.days,len(x),label+' 样本数')
            if 'target' in frame:
                check(np.array_equal(frame.target.to_numpy(),(ann[j]>=.15)&(dd[j]<=.10)),
                      label+' 双门槛判定有误')
    return total


def verify(out):
    hashes=dict(HASH)
    frozen=ROOT/'freeze.json'
    if frozen.is_file():
        mapping=json.loads(frozen.read_text(encoding='utf8'))
        if 'parent/engine/data/etf_prices.csv' in mapping:
            hashes.update(mapping)
    for name,h in hashes.items():
        check(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h, '输入摘要不符 '+name)
    panel=read(ROOT/'parent/engine/data/etf_prices.csv')
    ref=read(ROOT/'anchors.csv')
    anchors=read(ROOT/'anchor_returns.csv')
    variants=read(ROOT/'versions.csv')
    ids=variants.key.tolist()
    check(len(ids)==len(set(ids)) and set(BASE)<=set(ids), '账户注册表不符')
    dates=panel.date.to_numpy()
    check((dates[1:]>dates[:-1]).all(), '日期重复或乱序')
    start=panel.date.tolist().index('2008-06-02')
    days=dates[start:]
    check(len(days)==4654 and days[-1]=='2026-11-30', '历史区间不符')
    op=panel[['open_'+k for k in ASSETS]].to_numpy()
    cl=panel[['close_'+k for k in ASSETS]].to_numpy()
    check(np.isfinite(op).all() and np.isfinite(cl).all() and min(op.min(),cl.min())>0, '开收盘价无效')
    months=np.flatnonzero(dates[:-1].astype('U7')!=dates[1:].astype('U7'))
    months=months[months>=start-1]
    check(len(months)==222 and months[0]==start-1, '月末日程不符')
    avg=panel.close_DBC
    state=avg.rolling(20).mean()-avg.rolling(120).mean()
    guard=state.replace(0.,np.nan).ffill().lt(0.).to_numpy()
    tg=read(out/'targets.csv')
    orders=read(out/'orders.csv.gz')
    ledger=read(out/'ledger.csv.gz')
    nav=read(out/'nav.csv')
    streams=read(out/'returns.csv.gz')
    results=read(out/'results.csv')
    for frame in [orders,tg,ledger,results]:
        check(set(frame.key)==set(ids), '账户不齐')
    for x in [nav,streams,anchors]:
        check(np.array_equal(x.date,days), '账户日期不符')
    check(set(nav.columns)==set(ids)|{'date'},'净值列与登记数量不一致')
    check({'cagr','max_drawdown','daily_es95','sortino','calmar','sharpe'}<=set(results.columns),'缺绩效字段')
    w,max_rc=inspect_targets(tg, ids, ref, dates, cl, months, guard)
    at=start-1
    val,actual,fee,request=replay(w,months-at,op[at:],cl[at:],guard[at:])
    net=val[1:]/val[:-1]-1.
    rf=cl[start:,6]/cl[at:-1,6]-1
    count=inspect_metrics(results,days,net,rf,ids,fee)
    worst=0.
    for j,m in enumerate(MODES):
        columns=[k+'_'+m for k in ids]
        saved=streams[columns].to_numpy()
        diff=np.max(np.abs(saved-net[:,j,:]))
        worst=max(worst,float(diff))
        match(saved,net[:,j,:],m+' 逐日收益',1.e-10)
        cols=[k+'_'+m for k in BASE]
        match(anchors[cols],streams[cols],m+' 基准逐日收益',1.e-10)
    over=op[start:]/cl[at:-1]
    intraday=cl[start:]/op[start:]
    gap=0.
    for j,k in enumerate(ids):
        tx=orders[orders.key==k]
        tag=k+' '
        check(tx.execution.is_unique and tx.execution.is_monotonic_increasing, tag+'重复或乱序成交')
        check(np.array_equal(tx.execution,days[request[:,j]]),tag+'订单日期不符')
        check(np.array_equal(tx.signal,dates[at:-1][request[:,j]]),tag+'非收盘定单次开盘成交')
        check(np.array_equal(tx.signal[tx.monthly==1],dates[months]),tag+'月末订单缺失')
        check(set(tx.monthly)<={0,1},tag+'未知订单类型')
        match(tx.loc[tx.monthly==0,['SPY','TLT','IEF','GLD','QQQ']],0.,tag+'月中交易非商品资产')
        match(tx[ASSETS].sum(axis=1),0.,tag+'资金净额',USD)
        notional=tx[ASSETS].abs().sum(axis=1)
        match(tx.turnover_usd,notional,tag+'成交额',USD)
        match(tx.fee,notional*.001,tag+'成本',USD)
        txn=tx.set_index('execution').reindex(days).fillna(0.)
        match(txn[ASSETS],actual[:,j],tag+'七资产开盘成交额',USD)
        frame=ledger[ledger.key==k]
        check(np.array_equal(frame.date,days),tag+'不完整日账')
        match(frame.fee,txn.fee,tag+'日费用',USD)
        match(frame.fee,fee[:,0,j],tag+'独立费用',USD)
        match(frame.turnover.to_numpy()*val[:-1,0,j],txn.turnover_usd,tag+'日换手',USD)
        match(frame.nav,nav[k],tag+'日账与净值表',USD)
        match(frame.nav,val[1:,0,j],tag+'份额重放',USD)
        # 另一条核算路径只读现金与成交金额，分别复核隔夜、交易净额、日内价差。
        weights=frame[ASSETS].to_numpy()
        check(weights.min()>=-TOL,tag+'负持仓')
        match(weights.sum(axis=1),1.,tag+'日权重')
        closing=frame.nav.to_numpy()[:,None]*weights
        prior=np.vstack([np.eye(7)[-1]*CAPITAL,closing[:-1]])
        opened=prior*over
        after=opened+txn[ASSETS].to_numpy()
        after[:,-1]-=txn.fee.to_numpy()
        check(after.min()>=-1.e-6,tag+'开盘资金不足')
        match(after*intraday,closing,tag+'收盘持仓金额',USD)
        pnl=(opened-prior)+after*(intraday-1.)
        match(pnl,frame[['pnl_'+s for s in ASSETS]],tag+'各资产损益',USD)
        total=CAPITAL+np.cumsum(pnl.sum(axis=1)-txn.fee.to_numpy())
        match(total,nav[k],tag+'合并日净值',USD)
        gap=max(gap,float(np.abs(total-nav[k]).max()),float(np.abs(val[1:,0,j]-nav[k]).max()))
    return dict(accounts=len(ids),anchor_paths=len(BASE)*len(MODES),return_paths=len(ids)*len(MODES),
                windows=count,targets=len(tg),orders=len(orders),account_days=len(ledger),
                max_daily_return_error=worst,max_nav_error_usd=gap,max_euler_excess=max_rc)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,default=ROOT/'evidence')
    args=parser.parse_args()
    print('PASS',json.dumps(verify(args.out),ensure_ascii=False))


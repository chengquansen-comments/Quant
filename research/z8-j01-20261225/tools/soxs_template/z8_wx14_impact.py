"""WX14 synchronized portfolio losses, conditional tails, dependence timing and matched event controls."""
from .z8_wx14_overlap import *
from .z8_wx14_lead_r2 import predict
diagnostic=R/'z8-wx14-impact_20261226'
def pct(s,n,level):
    return float(np.quantile([float(q[n]) for q in s],level))if s else None
def total(s,n):return sum(float(q[n])for q in s)
def grouped(p,names0):
    d=defaultdict(list)
    for q in p:d[tuple(q[n]for n in names0.split())].append(q)
    return d
def ep(s):
    # One re-entry every 21 days. Keep only the first day without peeking at later severity.
    keep=[]
    for q in sorted(s,key=lambda u:u['day']):
        if not keep or (date.fromisoformat(q['day'])-date.fromisoformat(keep[-1]['day'])).days>=21:keep.append(q)
    return keep
def run():
    diagnostic.mkdir(exist_ok=True)
    p=read_json(extra/'protocol.json')
    p.update(strategy_id='Z8.WX14-impact',data_visibility=dict(overlap=verified(extra),market=verified(market),prediction=verified(predict),code=digest(Path(__file__))))
    p['parameters'].update(method='事后归因。以同日任务数区分单币与多币，用同步分钟损失/各币各自最差之和识别峰值同步程度。退出风险同时看账户占比与原量占比。原量匹配以同段、同类、同成本最近名义对数距离的单币任务为参照，可重复匹配，另列两倍以内共同覆盖。对齐UTC20的市场日与加密持仓，分列全部大跌、日初已持有两腿以上、净亏损两腿以上，按日初市值和真实模拟成交计，不累加单币峰值。逐事件事前/当天/移出后比较含重叠的21日线，并检查剔除事件日后的未来独立区间。')
    freeze(diagnostic,p)
    clears=grouped(data(extra,'sell_days'),'cost key kind')
    waves=grouped(data(extra,'crisis_days'),'cost key');all0=grouped(data(extra,'daily'),'cost key')
    table=[];sell=[];matched=[];dates=[];pair=[];tails=[];control=[]
    for c,k in product(cost,main):
        for ph,l,r in spans:
            ok=lambda q:ph=='all'or q['phase']==ph
            whole=[q for q in all0[c,k]if ok(q)]
            crisis=[q for q in waves[c,k]if ok(q)]
            assert sum(int(q['crisis'])for q in whole)==len(crisis)
            info=dict(cost=c,key=k,phase=ph)
            neg=[q for q in crisis if int(q['losers'])>=2]
            held=[q for q in crisis if int(q['held'])>=2]
            base0=[q for q in waves[c,'J01']if ok(q)]
            anchor={q['day']for q in base0 if int(q['held'])>=2}
            linked=[q for q in crisis if q['day']in anchor]
            extreme=max(held,key=lambda q:float(q['loss']),default=None)
            high=max(held,key=lambda q:float(q['worst']),default=None)
            assert all(float(q['worst'])+1.e-8>=float(q['loss']) for q in crisis)
            table.append(dict(**info,days=len(whole),hit=len(crisis),held2=len(held),negative2=len(neg),first=len(ep(crisis)),at_open=len(linked),
                pnl=total(crisis,'net'),pnl_rest=total(whole,'net')-total(crisis,'net'),held_cash=total(held,'net'),held_same=total(linked,'net'),
                loss2=total(neg,'net'),mean=total(held,'loss')/max(1,len(held)),p95=pct(held,'loss',.95),mae95=pct(held,'worst',.95),
                worst=float(extreme['loss'])if extreme else None,worst_day=extreme['day'] if extreme else None,mae=float(high['worst'])if high else None,mae_day=high['day'] if high else None))
            ref_day={q['day']:q for q in base0}
            for q in crisis:
                if ph!='all':continue
                b=ref_day[q['day']]
                dates.append(dict(**q,reference=b['net'],reference_peak=b['worst'],change=float(q['net'])-float(b['net'])))
            for kind in ['clear','cut_lot','all']:
                sl=[q for q in clears[c,k,kind]if ok(q)]
                one=[q for q in sl if int(q['legs'])==1];several=[q for q in sl if int(q['legs'])>1]
                for label,x in [('single',one),('multi',several),('all',sl)]:
                    if not x:continue
                    top=max(x,key=lambda q:float(q['adverse']))
                    loss=total(x,'adverse');sep=total(x,'sum_low')
                    sell.append(dict(**info,scope=kind,count=label,n=len(x),n_co=sum(int(v['same_loss'])>=2 for v in x),median_nom=pct(x,'nominal',.5),sum_nom=total(x,'nominal'),sum_cash=total(x,'cash'),
                        wloss=loss/total(x,'nominal'),loss95=pct(x,'relative',.95),mae50=pct(x,'account',.5),mae95=pct(x,'account',.95),
                        maemax=top['account'],peak_date=top['signal'],peak_nominal=top['nominal'],peak_net=top['cash'],peak_legs=top['assets'],fraction=loss/sep if sep>0 else None))
                if ph!='all' and one and several:
                    for row in several:
                        cn=float(row['nominal']);other=min(one,key=lambda q:abs(np.log(float(q['nominal'])/cn)))
                        ratio=float(other['nominal'])/cn
                        matched.append(dict(**info,scope=kind,day=row['signal'],other=other['signal'],nominal=cn,ratio=ratio,close=int(.5<=ratio<=2.),
                          risk=float(row['relative']),counter=float(other['relative'])))
                if kind=='clear':
                    for (asset,),q in grouped(several,'assets').items():
                        pair.append(dict(**info,assets=asset,n=len(q),max=pct(q,'account',1.),weighted=total(q,'adverse')/total(q,'nominal')))
    # Compare the same profiles at matched coin-notional size. Do not give new single-leg observations independent weight.
    for (c,k,ph,kind),q in grouped(matched,'cost key phase scope').items():
        keep=[v for v in q if v['close']]
        control.append(dict(cost=c,key=k,phase=ph,scope=kind,n=len(q),used=len(keep),unique=len(set(v['other']for v in keep)),risk=total(keep,'risk')/len(keep)if keep else None,base=total(keep,'counter')/len(keep)if keep else None))
    # Forecast error in contiguous calendar blocks; expanding probability model is trained only on elapsed labels.
    for key,q in grouped(data(predict,'oos'),'basket horizon train').items():
        for ph,l,h in spans:
            ix=[v for v in q if l<=int(v['i'])<h]
            if not ix:continue
            for model in ['base','pearson','down','both']:
                pred=np.array([float(v[model])for v in ix]);y=np.array([float(v['y'])for v in ix])
                tails.append(dict(basket=key[0],horizon=key[1],train=key[2],phase=ph,model=model,n=len(ix),pred=pred.mean(),actual=y.mean(),score=np.mean((pred-y)**2)))
    for name,seq in [('impact',table),('exits',sell),('linked',matched),('dates',dates),('pairs',pair),('control',control),('calibration',tails)]:
        rowsave(diagnostic,name+'.csv',seq)
    finish(diagnostic,dict(rows=len(table),sell=len(sell),forward=0));print(verified(diagnostic))
if __name__=='__main__':run()

"""Joint diagnostics for all predeclared main paths and the post hoc G/N test."""
from .z8_wx14_impact import *
from . import z8_wx14_add_r2 as add
combined=R/'z8-wx14-synthesis_20261226'
def run():
    combined.mkdir(exist_ok=True)
    p=read_json(add.out/'protocol.json')
    p.update(strategy_id='Z8.WX14-synthesis',data_visibility=dict(initial=verified(diagnostic),follow=verified(add.out),script=digest(Path(__file__))))
    p['parameters'].update(diagnostic='事后同窗诊断。固定J01起始持仓两币以上日期，价格结算至UTC20，休市日保留。对原持仓和新仓累计影响分别报告，分钟低点取同时点，按初始任务日划分。相同日期、固定三币样本和加入HYPE的四币样本分开。')
    freeze(combined,p)
    ends=data(extra,'sell_days')+data(add.out,'exit')
    markets=data(extra,'crisis_days')+data(add.out,'market')
    rows=[];dates=[];stock=[];co=[]
    for (c,k),r in grouped(markets,'cost key').items():
        b=[v for v in markets if v['key']=='J01' and v['cost']==c]
        assert [q['day']for q in b]==[q['day']for q in r]
        z=add.out if k in add.center else out
        a=dict(np.load(z/'parts'/f'{c}-{k}-normal.npz'))
        xs=dict(np.load(out/'parts'/f'{c}-X50-110-normal.npz'))
        base0=dict(np.load(out/'parts'/f'{c}-J01-normal.npz'))
        ds=du_dates()
        for i in range(1300):
            if a['stage'][i,5]>0 or a['budget'][i,12]>.01 or a['stage'][i,6]>0:
                stock.append(dict(key=k,cost=c,i=i,signal=ds[i],phase='pre'if i<982 else 'post',goal=a['chosen'][i,:4].sum(),
                    fraction=a['roll'][i,8],scenario_before=a['budget'][i,8],scenario_after=a['budget'][i,9],new_risk=a['budget'][i,9]-a['budget'][i,8],
                    old_buy=a['budget'][i,10],asked=a['stage'][i,5],bought=a['bought'][i],sold=a['sales'][i,:,:,1].sum(),X_bought=xs['bought'][i],J01_bought=base0['bought'][i]))
        for ph,l,h in spans:
            anchor=[i for i,q in enumerate(b)if int(q['held'])>=2 and (ph=='all'or q['phase']==ph)]
            v=[r[i]for i in anchor]
            groups0=[q for q in ends if q['cost']==c and q['key']==k and l<=int(q['i'])<h]
            s=a['book'][l:h,1]
            allcash=total(v,'net')
            info=dict(cost=c,key=k,phase=ph,hit=len(v),joint_negative=sum(int(q['losers'])>=2 for q in v),
               mean=total(v,'loss')/len(v),p95=pct(v,'loss',.95),close_max=pct(v,'loss',1.),mae95=pct(v,'worst',.95),mae=pct(v,'worst',1.),
               worst=max(v,key=lambda q:float(q['worst']))['day'],net=allcash)
            if ph=='all':
                info.update(crypto=float(s.sum()),other=float(s.sum())-allcash,ref_net=total([b[i]for i in anchor],'net'))
            for tag in ['clear','cut_lot','all']:
                g=[q for q in groups0 if q['kind']==tag and int(q['legs'])>=2]
                worst=max(g,key=lambda q:float(q['adverse']))
                info.update({tag+'_'+n:y for n,y in dict(n=len(g),mae95=pct(g,'account',.95),mean=total(g,'account')/len(g),max=worst['account'],day=worst['signal'],sum_ratio=total(g,'adverse')/total(g,'sum_low'),
                    wloss=total(g,'adverse')/total(g,'nominal'),cash=total(g,'cash'),overlap=sum(int(q['same_loss'])>1 for q in g)).items()})
            rows.append(info)
        for j in range(len(r)):
            if int(b[j]['held'])>=2:dates.append(dict(**r[j],ref_loss=b[j]['loss'],ref_worst=b[j]['worst']))
    with np.load(market/'matrix.npz')as z:
        rr=z['r']
        for row in data(market,'events'):
            if row['phase']!='post' or row['basket']!='actual' or float(row['a'])!=1.:continue
            i=int(row['i'])
            for tag,l,h in [('before',-21,0),('incl',-20,1),('after',1,22)]:
                rho=np.corrcoef(rr[i+l:i+h].T)
                co.append(dict(day=row['day'],stage=tag,three=off(rho[:3,:3]),four=off(rho),hype=float(rho[3,:3].mean())))
    for n,res in [('risk',rows),('significant_days',dates),('co',co),('stock',stock),('exit_days',[q for q in ends if int(q['legs'])>=2])]:rowsave(combined,n+'.csv',res)
    finish(combined,dict(candidates=len(rows)//6,forward=0));print(verified(combined))
def du_dates():return read_json(du.signal.sleeves/'ledger.json')['main']['dates']
if __name__=='__main__':run()

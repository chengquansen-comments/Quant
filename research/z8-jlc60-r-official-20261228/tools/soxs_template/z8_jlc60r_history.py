"""Reconcile three simulated sleeves with the same risk ledger, for research only."""
import csv
import io
import numpy as np
from tools.data_center.storage import atomic_write
from . import z8_jlc60r_official as reg


def export(directory,cost,sleeve,records):
    text=io.StringIO(newline='')
    w=csv.DictWriter(text,fieldnames=list(records[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(records)
    path=directory/f'{cost}-{sleeve}.csv'
    payload=text.getvalue().encode('utf-8-sig')
    if path.exists():
        reg.check(path.read_bytes()==payload,'基准切片漂移 '+path.name)
    else:
        atomic_write(path,payload)
    return reg.digest(path)


def prepare():
    from . import z8_jlc60r_review as review
    from . import z8_jla_panel as model
    reg.check(__debug__ and tuple(reg.PARAMS)==model.family9[reg.KEY], '参数不一致')
    reg.match(reg.CAT/'JLV.binding.json',reg.BINDING)
    for name,h in reg.HISTORY.items():
        reg.match(reg.BUNDLE/name,h)
    files={};summary={}
    symbols=['BTC','ETH','SOL','HYPE','SOXS','SOXL','SPY','LLY','GLD','SLV','BNO']
    for cost in reg.COSTS:
        original=reg.SOURCE/f'normal-{cost}-{reg.KEY}.npz'
        inputs=reg.read_json(reg.BUNDLE/f'{cost}-inputs.json')
        reg.match(original,inputs['source'])
        reg.check(inputs['strategy']==reg.ID and inputs['cost']==cost and inputs['simulation_only'] is True,
                  '模拟交接帧身份不符')
        frames=inputs['frames']
        x=model.read9(cost,reg.KEY)
        n=len(frames)
        reg.check(n==1300 and list(model.d34[:-1])==[r['day']for r in frames],'共同期不符')
        nav=x['nav'];b=x['book'];pl=model.money(x)
        np.testing.assert_allclose(pl.sum(1),b[:,0],atol=1.e-6)
        np.testing.assert_allclose(np.diff(nav)/nav[:-1],pl.sum(1)/75000,atol=1.e-9)
        gross=b[:,[6,7,5]]/75000
        np.testing.assert_allclose(gross.sum(1),b[:,8]/75000,atol=1.e-9)
        state=dict(age_cut=[0.,0.],deferred=0.,up=0,next_v7=frames[0]['prior_core'][4:])
        slices={k:[]for k in reg.SLEEVES}
        for i,frame in enumerate(frames):
            y=review.close(frame,state,75000.)
            state=y['state']
            np.testing.assert_allclose(y['core'],x['goal'][i],rtol=1e-10,atol=1e-9)
            np.testing.assert_allclose([y['pressure_before'],y['pressure_after']],x['decision'][i,1:3],atol=1.e-9)
            np.testing.assert_allclose(state['next_v7'],x['conservative'][i,4:],atol=1.e-9)
            np.testing.assert_allclose(state['age_cut'],x['ages'][i,2:4],atol=1.e-9)
            np.testing.assert_allclose(sum(y['third']),x['third'][i],atol=1.e-9)
            for j,(key,legs) in enumerate(zip(reg.SLEEVES,[range(4),range(4,7),range(7,11)])):
                row=dict(strategy=reg.ID,sleeve=key,cost=cost,decision=frame['day'],settlement=model.d34[i+1],
                         basket='pre' if i<982 else 'post',execution_usdt=75000,
                         net_usdt=pl[i,j],contribution=pl[i,j]/75000,gross=gross[i,j],
                         reserve=frame['reserve'],portfolio_net_usdt=b[i,0],
                         portfolio_index=nav[i+1]/75000,approval_stress=x['limits'][i,4])
                if j==2:
                    row.update(winner=x['assets'][i],old=x['prior'][i],target=x['third'][i],
                               ceiling=frame['third_limit'],committed=x['decision'][i,22])
                else:
                    row.update(weighted_age=y['inventory_age'][j],age_cut=state['age_cut'][j])
                for l in legs:
                    name=symbols[l]
                    row[name+'_held']=frame['held'][l]
                    row[name+'_pending']=frame['pending'][l]
                    row[name+'_target']=(y['core']+y['third'])[l]
                    if l<7:
                        row[name+'_pre_age']=frame['pre_age_core'][l]
                        row[name+'_age']=frame['inventory_age'][l]
                        row[name+'_prior']=frame['prior_core'][l]
                        if l>=4:row[name+'_next']=state['next_v7'][l-4]
                slices[key].append(row)
        for key,records in slices.items():
            files[f'{cost}-{key}.csv']=export(reg.BUNDLE,cost,key,records)
        for ph,l,h in model.spans:
            z=model.perf(x,x,l,h)
            summary[f'{cost}-{ph}']=dict(start=model.d34[l],end=model.d34[h],periods=h-l,
                 cagr=float(z['cagr']),calmar=float(z['calmar']),max_drawdown=float(z['dd']),
                 over20=int(z['n20']),days20=int(z['deep']),mean_reserve=float(z['reserve']),
                 sleeves={k:dict(mean_gross=float(gross[l:h,j].mean()),net_usdt=float(pl[l:h,j].sum()))
                          for j,k in enumerate(reg.SLEEVES)})
    result=dict(strategy=reg.ID,read_only=True,history_only=True,orders_enabled=False,
                reports=files,summaries=summary,parity_periods=2600)
    reg.write_frozen(reg.BUNDLE/'history.json',result)
    print('history',reg.digest(reg.BUNDLE/'history.json'),flush=True)
    return result


if __name__=='__main__':
    prepare()



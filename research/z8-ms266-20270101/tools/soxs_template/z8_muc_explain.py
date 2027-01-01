"""Post-hoc BTC risk and funding attribution. No new signal or model selection."""
from .z8_muc_cash import *
obs=home/'13-unit'
def run():
    if sealed(obs):return
    assert sealed(attrC)
    freeze(obs,[attrC,*stages],dict(scope='交易后归因。用有净持仓、当期买入或卖出的连续期段汇总盈亏。完整组合不重置成本。主动BTC利润归入同一个净合约，按正式或母版现金差比较。不得将重新分配的模拟盈亏当作分账实盘。'))
    try:
        tab=defaultdict(list)
        for c in costs:
            for k in subjects:
                f=raw(c,k);data=load(attrC/(c+'-'+k+'.npz'))['data']
                on=(data[:,0,1:3].sum(1)>0)|(f['core'][:,0]>1.e-10)
                for ph in ['actual','dual','post','late']:
                    l,h=phases[ph];sl=slice(l-cut,h-cut);active0=on[sl]
                    ret=data[sl,0,0]
                    edges=np.flatnonzero(np.diff(np.r_[False,active0,False].astype(int)))
                    values=[]
                    for i,e in edges.reshape(-1,2):
                        value=sum(ret[i:e]);values.append(value)
                        tab['runs'].append(dict(key=k,cost=c,phase=ph,start=dates[l+i],end=dates[l+e],length=e-i,net=value,left=i==0,right=e==len(ret)))
                    values=np.array(values);wins=values[values>1.e-9];loss=values[values< -1.e-9]
                    comb=f['rows'][l:h,:3].sum(1)*S
                    risk=lambda x:float(x@comb/(comb@comb))
                    tab['runs_summary'].append(dict(cost=c,key=k,phase=ph,n=len(values),win=len(wins),loss=len(loss),winRate=np.mean(values>0)if len(values)else '',payoff=-wins.mean()/loss.mean()if len(wins)and len(loss)else '',positive=wins.sum(),negative=loss.sum(),worst=min(values)if len(values)else 0.,btcCov=risk(ret),altCov=risk(data[sl,1:,0].sum(1)),gross=data[sl,0,5].sum(),net=ret.sum(),avg=f['core'][sl,0].mean(),btcDays=sum(f['core'][sl,0]>1.e-10)))
                if k in variants:
                    u=f['btcUnit']
                    assert not np.any((u[:,19]<1.e-12)&(f['goal'][:,0]>1.e-10))
                    for i in range(1300):
                        tab['daily'].append(dict(cost=c,key=k,decision=dates[i+cut],asof=panel(c)['ds'][i],state=u[i,0],volLimit=u[i,1],cap=u[i,5],native=u[i,6],independent=u[i,7],live=u[i,8],pending=u[i,9],altBefore=u[i,10],altAfter=u[i,11],floor=u[i,12],ask=u[i,13],free=u[i,14],released=u[i,15],owed=u[i,16],room=u[i,17],envelope=u[i,18],funded=u[i,19],legal=f['rights'][i,7],approval=f['goal'][i,0],endHeld=f['core'][i,0],btcNet=data[i,0,0],btcBuy=data[i,0,1],btcSell=data[i,0,2],fees=data[i,0,3],funding=data[i,0,4]))
        for name,rows in tab.items():csvout(obs,name,rows)
        end(obs,posthoc=True)
    except Exception:fail(obs);raise
if __name__=='__main__':run()
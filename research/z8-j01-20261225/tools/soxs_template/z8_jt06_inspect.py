"""JT04/06 decomposition. Inspect prior risk permissions without changing or bypassing them."""
from .z8_jt03_run import *
from . import z8_jt03_inputs_r2 as step
detail=root.with_name('z8-jt06-inspect_20261226')
def run():
    detail.mkdir(exist_ok=True)
    p=read_json(runpath/'protocol.json')
    p.update(strategy_id='Z8.JT06-inspect',data_visibility=dict(code=digest(Path(__file__)),results=verified(runpath),inputs=verified(inp),builder=digest(Path(step.__file__))),
         scoring='事后逐阶段归因，不另测买卖方案。对照JT03，核对同一信号进入风险预授权前、后和314/355后加密目标，统计增强倍率未下降但实际目标变小的日期和至下一收盘现金差。既有库存延续，不作因果推断。')
    freeze(detail,p)
    z=dict(np.load(runpath/'paths.npz'));ds=z['dates'].tolist()
    ix={(r['cost'],r['key']):i for i,r in enumerate(data(runpath,'metrics')) if r['scenario']=='normal'}
    pair=[];out=[];daily=[];oos=[];pred=data(scan,'oos')
    src=inspect.getsource(step.build)
    needle='return plan,semi,factor,actual'
    assert src.count(needle)==1
    src=src.replace(needle,'return plan,semi,factor,actual').replace('"+line+",factor,now"','"+line+",factor,now,scale"').replace('plan,semi,factor,actual=ns','plan,semi,factor,actual,perm=ns').replace(needle,needle+',perm')
    scope=dict(vars(step));exec(src,scope)
    for c in cost:
        raw,s=assets(c);F,T,P,R,_=st.pct.events0.load(c);f=metrics(raw,21)
        alloc=prior5.allocation(c,raw,252,0)
        with np.load(inp/(c+'.npz'))as aa:targets=aa['dyn25'];budget=aa['crypto']
        for k in [primary[0],primary[1],focus,up]:
            index=allkeys.index(k);mode='pause'if k==up else specs[k][0]
            w,semi,factor,v,perm=scope['build'](c,raw,s,alloc,mode,21,f)
            np.testing.assert_allclose(post(c,F,T,P,R,{},w,factor,None),targets[index],atol=1.e-10,rtol=0)
            np.testing.assert_allclose(v,budget[index],atol=1.e-10)
            if k==primary[0]:
                orig=w;prev=perm;scale0=v;before=targets[index]
                continue
            assert np.min(v-scale0)>-1.e-10
            change=(targets[index,:,:4]-before[:,:4]).sum(1)
            smaller=change< -1.e-9
            x=ix[c,k];y=ix[c,primary[0]]
            a=z['book'][x];base=z['book'][y]
            diff=a[:,0]-base[:,0];ln=np.diff(np.log(z['nav'][x]/z['nav'][y]))
            for i in np.flatnonzero(smaller[:-1]):
                daily.append(dict(cost=c,key=k,day=ds[i],mult=v[i],base_mult=scale0[i],permission=min(perm[i,:4]),base_permission=min(prev[i,:4]),after_guard=sum(w[i,:4]),after_original=sum(orig[i,:4]),target=sum(targets[index,i,:4]),base=sum(before[i,:4]),cash=diff[i],log=ln[i]))
            for ph,l,h in spans:
                ids=np.flatnonzero(smaller[l:h])+l
                out.append(dict(cost=c,key=k,phase=ph,days=len(ids),before_guard_limited=sum((w[ids,:4].sum(1)<orig[ids,:4].sum(1)-1.e-9)),
                    more=sum(change[l:h]>1.e-9),lower_log=ln[ids].sum(),total_log=sum(ln[l:h]),lower_cash=diff[ids].sum(),all_cash=diff[l:h].sum()))
        for k,other in [(k,h)for k in primary[1:5]for h in [primary[0],*new[-5:-1]]]+[(primary[5],new[-1]),(primary[6],primary[5]),(primary[6],focus),(focus,primary[1])]:
            i,j=ix[c,k],ix[c,other]
            for ph,l,h in spans:
                y,r=z['nav'][[i,j],l:h+1]
                cash=(z['book'][i,l:h]-z['book'][j,l:h]).sum(0)
                pair.append(dict(cost=c,key=k,ref=other,phase=ph,relative=y[-1]/y[0]/(r[-1]/r[0])-1,cash=cash[0],crypto=cash[1],v7=cash[2],third=cash[3]))
        for market,ph,n in product(['crypto','v7'],['all','pre','post'],[1,5,10,21,63]):
            q=[t for t in pred if t['cost']==c and t['market']==market and (ph=='all'or t['phase']==ph) and int(t['step'])==n]
            assert all(t['fit_end']<t['start'] for t in q)
            mse=lambda model:np.mean([(float(t['log'])-float(t[model]))**2 for t in q])
            oos.append(dict(cost=c,market=market,phase=ph,step=n,count=len(q),base=mse('base'),augmented=mse('augmented'),gain=1-mse('augmented')/mse('base')))
    for name,r in [('pair',pair),('permissions',out),('days',daily),('prediction',oos)]:rowsave(detail,name+'.csv',r)
    finish(detail,dict(days=len(daily),forward=0));print(verified(detail))
if __name__=='__main__':run()

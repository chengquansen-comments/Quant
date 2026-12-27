"""WX40B. Chronological counterfactual value learning, common signals for both costs."""
from .z8_wx40_mandates import *
from .z8_wx25_state import A25
V=dest('wx40-value-r2')
modes=['never','always','mean','cycle','full']
cutoffs=range(504,1300,126)
def protocol():
    p=read_json(U/'protocol.json')
    p.update(strategy_version='1.0.1',strategy_id='Z8.WX40B-value',controls=[j1,active.refs[4]],variants={f'Z8.WX40B-{label(k)}-{mode}@1.0.1':[k,mode]for k in [0,4]for mode in modes},
      data_visibility=dict(source={t.name:verified(t)for t in [U,A25,A,study]},script=digest(Path(__file__))),
      parameters=dict(test='第504期起每126期扩窗。训练分块单列相对净差，尾段40期不足计算63期分位数。第64期起，只用结束在切点以前的同单模拟标签。以原始底座的模拟委托作训练，不追溯改变样本。两成本独立拟合，取较低预测大于零才启用既有D25。所有版本前504期不开，之后连续记账。原价、固定D25、历史均值、周期、周期加五行势能。共同收盘当时定开关，换仓才触发。延迟按同一冻结开关滞后一期。无新仓位阈值。',
        fit='因变量为下一收盘净差除以原请求额，按请求额加权。截距不惩罚，特征按原训练权重标准化，岭0.2。周期为双核心21/63四阶段，完整模型另用加密5、21、63期上下行差、效率、标准化动量、波动和已结算J01五责状态，额外滞后一日。日线同币统一规则，不使用未来成交或当日余量。',
        stop='各段及双成本同向胜原价和固定D25，净值回撤不得扩大，延迟和去前三块保留，仍须完整准入与前瞻。以完结126块为主，末短块计总收益，撤块仅扣同步差。已见历史单独研究，禁止择优。'),
      scoring='同单净差、实际重放终值差、日历回撤、尾损分别列示。相对同成本同延迟同底座。原价与固定D25双对照。')
    return p
def xy(c,k,os,m,r):
    a=[z for z in r if z['cost']==c and z['base']==label(k) and z['step']=='25']
    assert [int(z['i'])for z in a]==list(range(1300))
    u=np.array([[float(z[f])for f in ['request','net','after','before']]for z in a])
    phase=np.eye(4)[m['mix21'][:1300].astype(int).clip(0,3)]
    raw=np.column_stack([a for L in ['5','21','63'] for a in (os['v'+L][:,0,2:6],os[c+L][:,0,:5])])
    x=np.column_stack((phase,raw[np.maximum(np.arange(1300)-1,0)]))
    assert np.isfinite(x[64:]).all()
    return x,u
def score(x,u):
    out=np.zeros((1300,3))
    for t in cutoffs:
        i=np.where((np.arange(1300)>=64)&(np.arange(1300)<t-1)&(u[:,0]>0))[0]
        assert i[-1]+1<t
        w=u[i,0]/u[i,0].sum();y=u[i,1]/u[i,0];mean=w@y
        for j,n in enumerate([0,4,x.shape[1]]):
            z=x[:,:n];ds=z-w@z[i];z=ds/np.maximum(np.sqrt(w@(ds[i]**2)),1.e-8)
            beta=np.linalg.solve(z[i].T@(w[:,None]*z[i])+.2*np.eye(n),z[i].T@(w*(y-mean)))
            out[t:t+126,j]=mean+z[t:t+126]@beta
    return out
def run():
    V.mkdir(exist_ok=True);freeze(V,protocol());print('sealed',flush=True)
    os=dict(np.load(A25/'state.npz'));m=dict(np.load(study/'clock.npz'));r=data(U,'daily')
    d.boot(d.state());summ=[];folds=[];signals=[]
    for k in [0,4]:
        a={c:xy(c,k,os,m,r)for c in cost}
        s=np.minimum.reduce([score(*a[c])for c in cost])
        levels=np.column_stack((np.zeros(1300),np.arange(1300)>=504,s>0)).astype(int)*25
        for i,v in enumerate(s):signals.append(dict(base=label(k),i=i,day=m['dates'][i],**dict(zip(modes[2:],v))))
        for c,case in product(cost,['normal','delay']):
            ref=read(c,k,case);u=a[c][1]
            for j,mode in enumerate(modes):
                flag=levels[:,j];tag=dict(base=label(k),cost=c,case=case,mode=mode)
                if not j:b=ref
                else:
                    _,b=getbook(c,k+1,flag,case)
                    np.testing.assert_allclose(b['nav'][:505],ref['nav'][:505],atol=1.e-8)
                if j==1:always=b
                if j:store(V/f'{label(k)}-{c}-{case}-{mode}.npz',**{f:b[f]for f in ['nav','cal','book','order','inv','flow']})
                rr=np.diff(np.log(b['nav']/ref['nav']))
                def block(ph,l,h):
                    use=flag[l:h]>0
                    v=u[l:h][use]
                    if ph=='block':z=dict(relative=np.expm1(rr[l:h].sum()))
                    else:
                        z=funds.core.stats(b,ref,l,h);z['ddDiff']=z['dd']-funds.core.stats(ref,ref,l,h)['dd']
                    return dict(**tag,phase=ph,l=l,h=h,enabled=sum(use),mandates=sum(v[:,0]>0),shadow=v[:,1].sum(),extra=(v[:,2]-v[:,3]).sum(),**z)
                for t in cutoffs:folds.append(block('block',t,min(t+126,1300)))
                for ph,l,h in [('all',504,1300),('pre',504,982),('post',982,1300)]:
                    row=block(ph,l,h)
                    if j:
                        alt=always['nav'];row['vsAlways']=np.expm1(rr[l:h].sum()-np.log((alt[h]/alt[l])/(ref['nav'][h]/ref['nav'][l])))
                    else:row['vsAlways']=''
                    groups=[rr[t:min(t+126,h)].sum()for t in range(l,h,126)]
                    row['ex3']=np.expm1(sum(groups)-sum(sorted([max(x,0)for x in groups])[-3:]))if len(groups)>3 else ''
                    summ.append(row)
                print(tag,flush=True)
    for name,t in [('summary',summ),('folds',folds),('signals',signals)]:rowsave(V,name+'.csv',t)
    finish(V,dict(forward=0,orders=False,paths=32));print(verified(V))
if __name__=='__main__':run()

"""JF31-R and JF32-R: event economics, changes in effort, warning transitions and onset bias."""
from .z8_jf32_audit import *
diagnosis=root.with_name('z8-jf32-diagnostics_20261226')
failedDiag=diagnosis
diagnosis=root.with_name('z8-jf32-diagnostics-r2_20261226')
def start_mask(v,t,h):
    ans=np.zeros(len(t),bool)
    for j in range(4):
        last=-1
        for k in np.flatnonzero((t[:,0]==j)&v):
            if t[k,1]<last:continue
            ans[k]=True;last=t[k,1]+h
    return ans
def classify(z,a,task):
    get=lambda key:z['21_5_'+key][a['j'],a['t']]
    x=a['state'];gain=a['driver']>0;more=a['ratio']>1;buy=a['flow']>0
    if task=='fire':
        return dict(strong=x==1,weak=x==2,hot_new=(x==1)&gain,hot_old=(x==1)&~gain,
                    weak_new=(x==2)&gain,weak_old=(x==2)&~gain,hot_high=(x==1)&more,hot_low=(x==1)&~more,
                    weak_high=(x==2)&more,weak_low=(x==2)&~more,active_buy=buy,active_sell=~buy)
    if task=='bottom':
        return dict(high=more,low=~more,active_buy=buy,active_sell=~buy,improve=get('flow_change')>0,worse=get('flow_change')<=0,
                    high_buy=more&buy,high_sell=more&~buy,low_buy=~more&buy,low_sell=~more&~buy,new=gain,expired=~gain)
    return dict(transition=x==2,continuing=x==1,middle=x==0,other=x!=2,new_weak=(x==2)&gain,old_weak=(x==2)&~gain,
            high_weak=(x==2)&more,low_weak=(x==2)&~more)
def stats(a,m):
    i=a['t'][m];v=dict(rows=m.sum(),dates=len(np.unique(i)),chance=None,ret=None,median=None,up=None,low=None,high=None,breaks=None,unclear=None,exbig=None)
    if len(i):
        w=balance(i)
        avg=lambda y:np.average(y,weights=w)
        same=np.bincount(i,weights=w*a['ret'][m])[np.unique(i)]
        v.update(chance=avg(a['y'][m]),ret=same.mean(),median=np.median(same),up=avg(a['ret'][m]>0),
            low=avg(a['low'][m]),high=avg(a['high'][m]),breaks=avg(a['fail'][m]),unclear=avg((a['y'][m]==0)&(a['fail'][m]==0)),
            exbig=np.delete(same,np.argmax(abs(same))).mean()if len(same)>1 else None)
    return v
def run():
    from tools.market.jm8_v11 import write_frozen
    write_frozen(failedDiag/'failed_run.json',dict(protocol=digest(failedDiag/'protocol.json'),error='归因对照的当日目标数组误用币种在前的顺序，未输出归因。修正为日期在前，条件起点对齐原始时钟。'))
    diagnosis.mkdir(exist_ok=True)
    p=read_json(audit/'protocol.json')
    p.update(strategy_id='Z8.JF32-diagnostics-r2',variants={'Z8.JF31-R@0.1.0':'反弹首日和后续','Z8.JF32-R@0.1.0':'状态与原账本'},
      data_visibility=dict(previous=digest(failedDiag/'failed_run.json'),source=verified(audit),script=digest(Path(__file__)),account=verified(jd.runpath),signals=verified(jd.inp)),
      scoring='事后核对，不改变原主结论。各币先按单条件首次出现再去重，同日同组价格等权。反弹首日指前一期不满足反弹，持续日单列。分别加入主动买卖差、变化及信号年龄，固定原窗口和惩罚；另做只用首日训练和测试。重新检查JF29、30、32条件收益与J01、JV01原仓净贡献，未产生新订单。')
    freeze(diagnosis,p);z=open_data();ds=z['dates'].tolist()
    ledger=f22.reference(ds);desc=[];cash=[];decomp=[];selected=[];check=[]
    for task,h in tasks.items():
        a,pack=sample(z,21,5,task,h);t=a['t'];j=a['j']
        flag=z['21_5_'+task]==1
        prev=flag[j,t-1];first=~prev
        assert (first[a['first']]).all()
        all0=np.ones(len(t),bool);flags=classify(z,a,task)
        f0={'state':z['21_5_state'],'driver':z['21_5_driver'],'ratio':z['21_5_ratio'],'flow':z['21_5_flow']}
        f0['j'],f0['t']=np.indices(flag.shape)
        cumulative=classify(z,f0,task)
        cumulative['all']=np.ones_like(flag)
        refs=np.column_stack([j,t])
        for tag,mask in list(flags.items())+[('all',all0)]:
            aligned=flag&cumulative[tag]
            assert np.array_equal(mask,aligned[j,t])
            onboard=mask&~aligned[j,t-1]
            picked=start_mask(onboard,refs,h)
            if tag=='all':np.testing.assert_array_equal(picked,a['first'])
            for ph,l,r in spans:
                valid=(t>=l)&(t+h<=r)
                for scene,eligible in [('onset',picked),('all',mask)]:
                    sub=eligible&valid
                    desc.append(dict(task=task,phase=ph,tag=tag,rowscope=scene,**stats(a,sub)))
                for (c,k),(pnl,w) in ledger.items():
                    values=defaultdict(float)
                    for i in np.flatnonzero(picked&valid&(w[t,j]>1.e-10)):
                        values[t[i]]+=pnl[t[i]:t[i]+h,j[i]].sum()
                    arr=np.array(list(values.values()))
                    cash.append(dict(task=task,phase=ph,tag=tag,cost=c,ref=k,days=len(arr),net=arr.mean()if len(arr)else None,median=np.median(arr)if len(arr)else None))
            for i in np.flatnonzero(picked):
                selected.append(dict(task=task,tag=tag,name=coins[j[i]],day=ds[t[i]],end=ds[t[i]+h],label=int(a['y'][i]),ret=a['ret'][i],failed=int(a['fail'][i])))
        if task!='bottom':continue
        age=np.zeros_like(flag,dtype=float)
        for i in range(1,len(ds)):age[:,i]=flag[:,i]*(1+age[:,i-1])
        flow=a['flow'];change=z['21_5_flow_change'][j,t];elapsed=np.log1p(age[j,t])
        B=pack['base'];C=pack['update']
        pack.update(taker=np.column_stack([C,flow]),shift=np.column_stack([C,change]),age=np.column_stack([B,elapsed]),
           agefull=np.column_stack([pack['full'],elapsed]),simple=np.column_stack([B,flow,change]))
        used=['rate','base','update','effort','taker','shift','flow','simple','full','age','agefull']
        for kind,mask in [('all',all0),('first',first)]:
            b={n:v[mask]for n,v in a.items()};u=t[mask]
            for tr in (0,504):
                pr,_=predict(b,{n:v[mask]for n,v in pack.items()},h,tr,.05,used)
                for ph,l,r in spans:
                    valid=(u>=max(l,504))&(u+h<=r)
                    for label,ev in [('all',all0[mask]),('first',first[mask]),('later',prev[mask]),('onset',a['first'][mask])]:
                        if kind=='first'and label in ('first','later'):continue
                        sub=valid&ev
                        if sub.sum()<2:continue
                        for alg in used:
                            result=score(b['y'][sub],pr[alg][sub],balance(u[sub]))
                            decomp.append(dict(fit=kind,test=label,train=tr,phase=ph,method=alg,count=sum(sub),days=len(set(u[sub])),**result))
                    if kind=='all' and not tr:
                        for label,mask0 in [('first',first),('later',prev),('all',all0)]:
                            m=valid&mask0
                            for what,y in [('stop',a['y']),('fail',a['fail']),('unclear',(a['y']==0)&(a['fail']==0))]:
                                check.append(dict(phase=ph,case=label,metric=what,rows=sum(m),events=sum(y[m]),days=len(set(u[m])),rate=np.average(y[m],weights=balance(u[m]))))
    for n,r in [('conditions',desc),('contributions',cash),('signals',selected),('ablation',decomp),('status',check)]:rowsave(diagnosis,n+'.csv',r)
    finish(diagnosis,dict(events=len(selected),forward=0));print(verified(diagnosis))
if __name__=='__main__':run()

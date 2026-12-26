"""JF29-R/JF31-R2. Fix event membership before splitting by recent volume and incoming efficiency."""
from .z8_jf32_diagnostics_r2 import *
confirm=root.with_name('z8-jf32-cohorts_20261226')
def run():
    confirm.mkdir(exist_ok=True)
    p=read_json(audit/'protocol.json')
    p.update(strategy_id='Z8.JF32-cohorts',variants={'Z8.JF29-R@0.1.0':'先固定状态首日再分解','Z8.JF31-R2@0.1.0':'固定反弹事件、持续日与首次续弹'},
       scoring='事后反证。先按原旺火与虚火、反弹或者转虚状态起点去重，固定每组起点之后再以新增和相对量拆分。重算5根与3、7根邻域。另按四币共同的全反弹日模型区分初次满足、次日依然满足、仅留每个独立反弹首日后的第一次持续日、所有持续日。预测标签始终从各自决策重算，不能视作同一笔交易的收益。',
       data_visibility=dict(source=verified(audit),diagnostic=verified(diagnosis),code=digest(Path(__file__))))
    freeze(confirm,p)
    z=open_data();ds=z['dates'].tolist()
    out=[];risk=[];checks=[];paths=[]
    for n,g in grids:
        for task,h in tasks.items():
            a,pack=sample(z,n,g,task,h);t=a['t'];j=a['j'];x=a['state']
            now=a['driver']>0;high=a['ratio']>1
            status=z[f'{n}_{g}_state']
            if task=='fire':sets={'strong':x==1,'weak':x==2}
            elif task=='fade':sets={'transition':x==2,'other':x!=2}
            else:sets={'bounce':np.ones(len(t),bool)}
            jj=np.column_stack((j,t))
            for tag,mask in sets.items():
                if task=='bottom':selected=a['first']
                else:
                    prev=z[f'{n}_{g}_{task}'][j,t-1]==1
                    if tag=='other':prev&=(status[j,t-1]!=2)
                    else:prev&=(status[j,t-1]==(1 if tag=='strong'else 2))
                    selected=start_mask(mask&~prev,jj,h)
                splits=dict(all=selected,new=selected&now,old=selected&~now,high=selected&high,low=selected&~high,
                    new_high=selected&now&high,new_low=selected&now&~high)
                for kind,group in splits.items():
                    for ph,l,r in spans:
                        valid=group&(t>=l)&(t+h<=r)
                        out.append(dict(task=task,tag=tag,n=n,g=g,phase=ph,group=kind,**stats(a,valid)))
                    if kind=='all'and n==21 and g==5:
                        for i in np.flatnonzero(group):
                            paths.append(dict(task=task,tag=tag,name=coins[j[i]],i=t[i],day=ds[t[i]],end=ds[t[i]+h],ratio=a['ratio'][i],new=int(now[i]),ret=a['ret'][i],label=int(a['y'][i]),failed=int(a['fail'][i])))
            if task!='bottom':continue
            signal=z[f'{n}_{g}_bottom']==1
            prior=signal[j,t-1];second=prior&~signal[j,t-2]
            locked=set(zip(j[a['first']],t[a['first']]+1))
            isolated=np.array([(u,v) in locked for u,v in zip(j,t)])
            assert np.all(second[isolated])
            pack['simple']=np.column_stack([pack['base'],a['flow'],z[f'{n}_{g}_flow_change'][j,t]])
            for tr in (0,504):
                pred,_=predict(a,pack,h,tr,.05,['base','simple','full'])
                for ph,l,r in spans:
                    mask=(t>=max(504,l))&(t+h<=r)
                    for label,sub in [('initial',a['first']),('second',second),('first_repeat',isolated),('later',prior)]:
                        hit=mask&sub
                        if not hit.any():continue
                        for method in ['simple','full']:
                            checks.append(dict(n=n,g=g,train=tr,phase=ph,case=label,method=method,**diff(a,pred,'base',method,hit)))
                        if (n,g)!=(21,5)or tr or label!='later':continue
                        for name,subgroup in [('all',hit)]+[('omit-'+c,hit&(j!=i))for i,c in enumerate(coins)]:
                            if not subgroup.any():continue
                            for method in ['simple','full']:
                                days=calendar(a,pred,'base',method,subgroup,len(ds))[max(l,504):r-h+1]
                                for block in [63,126]:
                                    rng=np.random.default_rng(2932)
                                    risk.append(dict(phase=ph,omit=name,model=method,block=block,**diff(a,pred,'base',method,subgroup),**uncertainty(days,block,rng)))
    for n,values in [('split',out),('fixed',paths),('later',checks),('uncertainty',risk)]:rowsave(confirm,n+'.csv',values)
    finish(confirm,dict(rows=len(out),forward=0));print(verified(confirm))
if __name__=='__main__':run()

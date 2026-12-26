"""JF31-R3. Locate volume on either side of a closing low. Post hoc diagnosis, no tuning."""
from .z8_jf32_cohorts import *
lowpath=root.with_name('z8-jf31-volume_20261226')
def run():
    lowpath.mkdir(exist_ok=True)
    p=read_json(audit/'protocol.json')
    p.update(strategy_id='Z8.JF31-volume',variants={'Z8.JF31-R3@0.1.0':'低点前后成交量与主动买卖'},
      data_visibility=dict(panel=verified(panel),parent=verified(confirm),code=digest(Path(__file__))),
      scoring='事后诊断。原21/5反弹事件。最近6根最低收盘取最后一次，低点后一根到信号日与截至低点等长的紧邻窗口比较。比较量比、主动买卖差改善与以更少相对量换得的价格修复。另按当时已入篮币等权的63日动量方向和固定三币样本复核。增量模型用相同滚动时钟和惩罚，加入低点位置作为价格对照。')
    freeze(lowpath,p)
    z=open_data();ds=z['dates'];a,pack=sample(z,21,5,'bottom',10);j=a['j'];t=a['t']
    raw=jd.data(panel,'volume')
    xs=[];rows=[];subsets=[];sensitivity=[]
    data={s:np.array([[float(q[k]) for k in ('volume','buy','approx')] for q in raw if q['asset']==s]) for s in coins}
    _,tapes,_=jd.markets()
    market=np.array([tapes['crypto'][1][i]-tapes['crypto'][1][i-63]for i in tapes['crypto'][2]])
    for k,(i,at) in enumerate(zip(j,t)):
        s=coins[i];index=z['pos'+s][at];log=z['daily'+s]
        lag=int(np.argmin(log[index-5:index+1][::-1]))
        assert 1<=lag<=5
        post=data[s][index-lag+1:index+1];pre=data[s][index-2*lag+1:index-lag+1]
        volume=lambda block:block[:,0].sum()
        signed=lambda block:2*block[:,1].sum()/volume(block)-1
        vr=volume(post)/volume(pre);qr=post[:,2].sum()/pre[:,2].sum();fw=signed(post);delta=fw-signed(pre)
        r=log[index]-log[index-lag];before=log[index-lag]-log[index-2*lag]
        xs.append([lag,r,before,np.log(vr),fw,delta,r/vr])
        if a['first'][k]:
            rows.append(dict(name=s,t=at,day=ds[at],cut=z['cut'][i,at],end=ds[at+10],lag=lag,market=market[at],before=before,after=r,
                volume5=a['ratio'][k],volume=vr,turnover=qr,active=fw,delta=delta,stop=a['y'][k],broke=a['fail'][k],ret=a['ret'][k]))
    xs=np.stack(xs)
    conditions={'window':a['ratio']>1,'low':xs[:,3]>0,'flow':xs[:,5]>0,'buy':xs[:,4]>0}
    for ph,l,h in spans:
        for name,subset in [('all',j>=0),('legacy',j<3),('rising',market[t]>0),('falling',market[t]<=0)]+[('omit-'+s,j!=i)for i,s in enumerate(coins)]:
            for label,flag in conditions.items():
                for direction in [0,1]:
                    mask=subset&(t>=l)&(t+10<=h)&a['first']&(flag==direction)
                    subsets.append(dict(phase=ph,subset=name,measure=label,above=direction,
                         stops=int(a['y'][mask].sum()),broke=int(a['fail'][mask].sum()),**stats(a,mask)))
    pack['price']=np.column_stack([pack['base'],xs[:,:3]])
    pack['timing']=np.column_stack([pack['price'],xs[:,3:]])
    pack['combined']=np.column_stack([pack['full'],xs])
    for train in [0,504]:
        p,_=predict(a,pack,10,train,.05,['base','price','timing','full','combined'])
        for ph,l,h in spans:
            for sub,mask in [('all',t>=0),('first',a['first']),('later',z['21_5_bottom'][j,t-1]==1)]:
                v=mask&(t>=max(504,l))&(t+10<=h)
                for b,c in [('base','price'),('price','timing'),('full','combined')]:
                    sensitivity.append(dict(phase=ph,subset=sub,train=train,base=b,candidate=c,**diff(a,p,b,c,v)))
    for k,r in [('events',rows),('summary',subsets),('models',sensitivity)]:rowsave(lowpath,k+'.csv',r)
    finish(lowpath,dict(count=len(rows),forward=0));print(verified(lowpath))
if __name__=='__main__':run()

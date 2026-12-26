"""JF29–32 paired forecast audit, no parameter selection."""
from .z8_jf30_models import *
def getdata():
    with np.load(trial/'forecasts.npz')as file:return dict(file)
def consume(z,task,n=21,g=5,h=None,train=0,pen=.05):
    h=h or tasks[task]
    prefix=f'{task}_{n}_{g}_{h}_'
    sample={k[len(prefix):]:v for k,v in z.items() if k.startswith(prefix)and not k[len(prefix)].isdigit()}
    model=prefix+str(train)+'_'+str(int(100*pen))+'_'
    pred={k[len(model):]:v for k,v in z.items()if k.startswith(model)}
    return sample,pred
def diff(a,p,x,y,m):
    t=a['t'][m];w=balance(t);target=a['y'][m]
    u,v=[score(target,p[k][m],w) for k in (x,y)]
    return dict(days=len(set(t)),rows=len(t),prob=u['rate'],before=u['brier'],after=v['brier'],improve=1-v['brier']/u['brier'],a0=u['auc'],a1=v['auc'],
       auc_gain=v['auc']-u['auc']if v['auc']is not None and u['auc']is not None else None,accuracy0=u['hit'],accuracy1=v['hit'])
def calendar(a,p,x,y,m,N):
    t=a['t'][m];target=a['y'][m];w=balance(t)
    b=np.zeros((N,3))
    for i,k in enumerate([x,y]):b[:,i]=np.bincount(t,weights=(p[k][m]-target)**2*w,minlength=N)
    b[:,2]=b[:,0]-b[:,1]
    return b
def uncertainty(b,block,rng):
    n=len(b);i=rng.integers(0,n,(5000,int(np.ceil(n/block))))
    end=i+block;end[:,-1]-=i.shape[1]*block-n
    cs=np.vstack((np.zeros(3),np.cumsum(np.r_[b,b[:block]],0)))
    part=np.sum(cs[end]-cs[i],1)
    g=1-part[part[:,0]>0,1]/part[part[:,0]>0,0]
    return dict(valid=len(g),lower=np.quantile(g,.025),upper=np.quantile(g,.975),positive=(g>0).mean())
def fit_without(z,task,j):
    a,pack=sample(z,21,5,task,tasks[task]);keep=a['j']!=j
    sub={k:v[keep]for k,v in a.items()}
    out,_=predict(sub,{k:v[keep]for k,v in pack.items()},tasks[task],0,.05,models)
    return sub,out
def run():
    audit.mkdir(exist_ok=True)
    p=read_json(panel/'protocol.json')
    p.update(strategy_id='Z8.JF32-audit',data_visibility=dict(trial=verified(trial),features=verified(panel),code=digest(Path(__file__))),
       criteria='逐币剔除同时删除训练与测试资产后重拟合，逐年去掉起点或终点落入相应年的预测。按日配对均方概率误差，删除最有利的3个日期。循环块整日重采样保留无信号日，正改善为对照损失相对下降。')
    freeze(audit,p)
    z=getdata();ds=z['dates'].tolist();q=open_data();rng=np.random.default_rng(2932)
    rows=[];blocks=[];gates=[];stored=[];bydate=[]
    for name,(task,x,y) in comparisons.items():
        def add(a,p,m,label,phase='all',new=y):
            m=m&(a['t']>=504)
            r=dict(name=name,case=label,phase=phase,**diff(a,p,x,new,m));rows.append(r);return r
        a,pr=consume(z,task);t=a['t'];h=tasks[task]
        for ph,l,r in spans:
            valid=(t>=max(l,504))&(t+h<=r)
            add(a,pr,valid,'expanding',ph)
            add(a,pr,valid&a['first'],'onset',ph)
            add(a,pr,valid,'quote',ph,'qfull' if y=='full' else y)
            for length in (63,126):
                b=calendar(a,pr,x,y,valid,len(ds))[max(504,l):r-h+1]
                blocks.append(dict(name=name,phase=ph,block=length,**uncertainty(b,length,rng)))
        valid=t>=504
        if task=='bottom':add(a,pr,(a['fail']>0)|(a['y']>0),'resolved')
        if task=='fire':add(a,pr,a['state']>0,'typed')
        add(a,pr,np.array([q['cut'][j,i]==ds[i]and q['cut'][j,i+h]==ds[i+h] for j,i in zip(a['j'],t)]),'regular')
        for year in sorted(set(d[:4] for d in ds[504:])):
            add(a,pr,np.array([ds[i][:4]!=year and ds[i+h][:4]!=year for i in t]),'year-'+year)
        b=calendar(a,pr,x,y,valid,len(ds))
        best=[i for i in np.argsort(-b[:,2]) if b[i,2]>0][:3]
        add(a,pr,~np.isin(t,best),'remove3')
        for i in np.unique(t[valid]):
            bydate.append(dict(name=name,day=ds[i],base=b[i,0],after=b[i,1],gain=b[i,2],removed=int(i in best)))
        for j,c in enumerate(coins):
            u,v=fit_without(q,task,j);add(u,v,u['t']>=504,'asset-'+c)
        for n,g in grids[1:]:
            u,v=consume(z,task,n,g);add(u,v,u['t']>=504,f'neighbor-{n}-{g}')
        for train,pen in [(504,.05),(0,.02),(0,.10)]:
            u,v=consume(z,task,train=train,pen=pen)
            add(u,v,u['t']>=504,'rolling' if train else f'penalty-{pen}')
        for period in (5,10,21):
            u,v=consume(z,task,h=period)
            add(u,v,u['t']>=504,'horizon-'+str(period))
        for i in np.flatnonzero(valid):
            stored.append(dict(name=name,asset=coins[a['j'][i]],index=t[i],day=ds[t[i]],end=ds[t[i]+h],outcome=a['y'][i],ret=a['ret'][i],p0=pr[x][i],p1=pr[y][i],onset=int(a['first'][i])))
        def gate(label,items,need=None):
            items=list(items);num=sum(bool(ok) for ok in items);goal=need or len(items)
            gates.append(dict(name=name,gate=label,total=len(items),pass_count=num,need=goal,passed=int(num>=goal)))
        allx=[r for r in rows if r['name']==name]
        gate('main',[r['improve']>0 and r['auc_gain']>0 for r in allx if r['case'] in ('expanding','rolling')])
        gate('blocks',[r['lower']>0 for r in blocks if r['name']==name and r['phase']=='all'])
        for test in ('neighbor','year','asset','remove3','onset','quote','penalty','regular'):
            if test=='quote' and name=='JF29':continue
            gate(test,[r['improve']>0 for r in allx if r['case'].startswith(test)and r['phase']=='all'],3 if test=='neighbor'else None)
    for n,v in [('comparisons',rows),('blocks',blocks),('gates',gates),('predictions',stored),('dates',bydate)]:rowsave(audit,n+'.csv',v)
    finish(audit,dict(passed={s:all(r['passed']for r in gates if r['name']==s)for s in comparisons},forward=0));print(verified(audit))
if __name__=='__main__':run()

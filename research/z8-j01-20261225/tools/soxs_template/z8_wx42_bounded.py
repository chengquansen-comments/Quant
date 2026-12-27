"""WX44D. Support-preserving kernel regression control and frozen worst day audit."""
from .z8_wx42_veto import *
K44=dest('wx44-bounded')
bound=['kernel-base','kernel-joint']
def protocol():
    p=read_json(S44/'protocol.json')
    p.update(strategy_id='Z8.WX44D-bounded',variants={f'Z8.WX44D-{k}@1.0.0':k for k in bound+['flat-kernel']},
       data_visibility=dict(parent=verified(C44),source=verified(S44),forecasts=verified(P42),script=digest(Path(__file__))))
    p['parameters'].update(check='见到岭回归给最大上行与下行负幅度后追加。21期按训练标准差归一化，对每个旧窗口按高斯核加权，指数为负二分之一的平均标准化距离平方。效应全用训练集真实路径的凸组合，因而保留经济边界。训练分位分布剔除与该行重叠的近邻，训练标签均早于切点。控制组、联合两组，规则与额度不变。按两段记录误差，相对训练均值、核控制组及岭模型分别比较。联合做恒定名义匹配与执行压力，合计19条可交易研究路径含基准。再查J01最差十日与当时决策。禁止用结论改模型。')
    return p
def kernel(x,y,t,n):
    a=x[64:t-21];b=y[64:t-21];scale=np.maximum(a.std(0),1.e-7)
    z=np.vstack((a,x[t:n]))/scale;u=z[:len(a)]
    norm=(z*z).mean(1);dist=(norm[:,None]+norm[:len(a)]-2*z@u.T/z.shape[1]).clip(min=0)
    i=np.arange(len(a));dist[:len(a)][np.abs(i[:,None]-i)<21]=np.inf
    w=np.exp(-.5*(dist-dist.min(1)[:,None]));w/=w.sum(1)[:,None]
    r=w@b;p=r[len(a):]
    assert min(p[:,:2].ravel())>=0 and (p[:,2]>=-p[:,0]-1.e-10).all()and(p[:,2]<=p[:,1]+1.e-10).all()
    rank=np.column_stack([np.searchsorted(np.sort(r[:len(a),j]),p[:,j],side='right')/len(a)for j in range(3)])
    return np.c_[p,rank,1/(w[len(a):]**2).sum(1)]
def run():
    K44.mkdir(exist_ok=True);freeze(K44,protocol());print('sealed',flush=True)
    z=dict(np.load(P42/'paths.npz'));o=dict(np.load(A25/'state.npz'));ds=z['ds'].tolist()
    forecasts={};metrics=[];accuracy=[];tails=[];checks=[];ret={};family=['J']+trials+extra44+bound
    for c in cost:
        ref=load44(c,'J');p=ref['nav'];f=features(o,c,np.log(p/p[0]));y=z[c+'21']
        for name in ['base','joint']:
            s=c+'21'+name;x=np.full((1300,7),np.nan)
            for t in range(504,1300,126):
                n=min(t+126,1300);x[t:n]=kernel(f[name],y,t,n)
            forecasts[s]=x
            for ph,l,h in periods:
                for alignment in ['head','tail']:
                    i=np.arange(l if alignment=='head'else h-(h-l)//21*21,h-20,21)
                    for j,target in enumerate(targets):
                        loss=lambda a:np.mean((a-y[i,j])**2)
                        e=loss(x[i,j]);raw=z[s][l:h,j]
                        accuracy.append(dict(cost=c,phase=ph,align=alignment,key=name,target=target,n=len(i),rawNegative=sum(raw<0),neg=sum(x[l:h,j]<0),vsRidge=1-e/loss(z[s][i,j]),vsMean=1-e/loss(z[s][i,j+6]),vsBase=1-e/loss(forecasts[c+'21base'][i,j])))
    store(K44/'bounded.npz',**forecasts)
    d.boot(d.state())
    for c in cost:
        series={k:load44(c,k)['nav']for k in ['J']+trials}
        series.update({k:np.load(C44/f'{c}-normal-{k}.npz')['nav']for k in extra44})
        mean=lambda x:x['book'][504:,8].mean()/size
        for case in ['normal','delay','half','stuck']:
            b=load44(c,'J',case)
            for key in (bound+['flat-kernel'] if case=='normal'else ['kernel-joint']):
                if key=='flat-kernel':
                    frac=np.clip(1-goal/mean(b),0,.3)
                    for j in range(3):
                        cut=np.r_[np.zeros(504),np.full(796,frac)]
                        x=book44(c,case,cut);err=mean(x)-goal
                        if abs(err)<=.001:break
                        frac=np.clip(frac+err/mean(b),0,.3)
                else:
                    cut=schedule(forecasts,key.split('-')[1]);x=book44(c,case,cut)
                    if case=='normal':series[key]=x['nav'];goal=mean(x)
                np.testing.assert_allclose(x['nav'][:505],b['nav'][:505],rtol=1.e-9)
                store(K44/f'{c}-{case}-{key}.npz',nav=x['nav'],cal=x['cal'],book=x['book'],cut=cut,peak=x['peak'])
                for ph,l,h in periods0+[('history',0,1300)]:
                    v=x['book'][l:h];metrics.append(dict(cost=c,case=case,key=key,phase=ph,**funds.core.stats(x,b,l,h),gross=v[:,8].mean()/size,peak=x['peak'][l:h,2].max(),newFirst=x['peak'][l:h,3].max(),turn=v[:,10].sum(),fees=v[:,14].sum(),fund=v[:,15].sum(),active=sum(cut[l:h]>1.e-10)))
                print(c,case,key,flush=True)
        ret[c]=np.column_stack([np.expm1(np.diff(np.log(series[k][504:])))for k in family])
        for j,k in enumerate(family):
            v=series[k];p=series['J'];w={}
            for n,t in product([126,252],[False,True]):
                test=rb.windows(ds[504:],v[504:],p[504:],n,t)
                w[str(n)+('T'if t else 'H')]=test['wins']/test['count']
            delta=np.diff(np.log(v/p));g={str(i):delta[i:min(h,i+21)].sum()for ph,l,h in periods for i in range(l,h,21)}
            checks.append(dict(cost=c,key=k,**w,**rb.dsr(ret[c],j,len(family)),**rb.concentration(g),ex3=np.expm1(sum(g.values())-sum(sorted([max(0,x)for x in g.values()])[-3:]))))
        b=load44(c,'J');x=load44(c,'joint');r=np.diff(b['nav'])/b['nav'][:-1]
        for i in np.argsort(r[504:])[:10]+504:
            a=b['book'][i,1:4]/size
            tails.append(dict(cost=c,signal=ds[i],end=ds[i+1],baseline=r[i],crypto=a[0],v7=a[1],third=a[2],cut=x['cut'][i],risk=z[c+'21joint'][i,3],opportunity=z[c+'21joint'][i,4],**{k:series[k][i+1]/series[k][i]-1 for k in ['joint','both-veto','kernel-joint']}))
    for name,v in [('tails',tails),('metrics',metrics),('accuracy',accuracy),('audit',checks),('pbo',[dict(blocks=n,pbo=rb.audit.pbo(ret,n,family)['pbo'])for n in [6,8]])]:rowsave(K44,name+'.csv',v)
    finish(K44,dict(orders=False,forward=0,qualified=[]));print(verified(K44))
if __name__=='__main__':run()

"""WX25F. Cluster the post hoc consecutive-decline comparison, retaining excluded paths."""
from .z8_wx25_sequence import *
F25=out25('episodes')
def configF():
    p=read_json(E25/'protocol.json')
    p.update(strategy_id='Z8.WX25F-episodes',variants={'Z8.WX25F-'+q+'@1.0.0':q for q in ['all','chain','first','late','twoBlocks','basket','withdraw']},
       data_visibility=dict(source={q.name:verified(q)for q in [A25,B25,C25,D25,E25]},code=digest(Path(__file__))))
    p['parameters'].update(episode='WX25E后追加。量化两个连续五期下行相对前一期不跌的条件差。63期仍正。重叠的21期价格窗口按同一市场同一阶段连通，分各自状态与合并状态分别保留首条，独立行情数仅为近似。按状态组删除最差一、三组后重算。用历史三币和老四资产重新识别，再在原信号日对照固定篮子未来收益。账户只取原J01实际模拟分仓，固定篮子不冒充新成交。')
    return p
def run():
    F25.mkdir(exist_ok=True);freeze(F25,configF());print('sealed',flush=True)
    O=dict(np.load(A25/'state.npz'));ds=O['dates']
    t0=np.load(C25/'forecast.npz')['i'];allrows=[];events=[];compare=[];clusters=[]
    for j,name in enumerate(names):
        col=[0,1,2,0,2][j];other=[3,1,4,0,2][j]
        for q in [0,1,2,3,4,5]:
            f,m,l,h,d=params[q]
            S,Y,path,_,_=tag25(O,q,[j,other]);r=O['v'+str(f)][:,j,7]
            v=np.concatenate([te for _,te in folds25(len(ds),h,d)])
            pull=np.isin(S[v,0],[3,4,5])
            assert not np.any((S[v,0]==3)&(r[v-f]>=0))
            for ph in phases:
                use=mask25(v,ph)
                for key,flag in [('first',pull&(r[v-f]>=0)),('continued',pull&(r[v-f]<0)),('easing',S[v,0]==3),('pushed', (S[v,0]==4)&(r[v-f]<0)),('strong',S[v,0]==0),('weak',S[v,0]==1)]:
                    t=v[flag&use]
                    if len(t)==0:continue
                    g=np.cumsum(np.r_[1,(np.diff(t)>h)|((t[:-1]<982)&(t[1:]>=982))])
                    tag=dict(q=q,name=name,phase=ph,kind=key)
                    power=O['mainpower'][:,col]
                    pnl=power[t+d+h]-power[t+d]
                    ret=path[t,0,0];net=Y[t,0,1]
                    values=np.array([ret[g==k].mean()for k in np.unique(g)])
                    order=np.argsort(values,kind='stable')+1
                    for sample,ix in [('daily',np.arange(len(t))),('spaced',np.flatnonzero(np.isin(t,disjoint(t,h)))),('cluster',np.flatnonzero(np.r_[True,np.diff(g)>0])),('drop1',np.flatnonzero(~np.isin(g,order[:1]))),('drop3',np.flatnonzero(~np.isin(g,order[:3])))]:
                        if not len(ix):continue
                        i=t[ix]
                        allrows.append(dict(**tag,sample=sample,n=len(i),groups=len(np.unique(g[ix])),down=mean(Y[i,0,3]),bear=mean(Y[i,0,1]),up=mean(Y[i,0,0]),repair=mean(Y[i,0,2]),ret=mean(path[i,0,0]),low=mean(path[i,0,1]),
                         peer=mean(path[i,1,0]),log=mean(pnl[ix]),gross=mean(O['maingross'][i,col]),loss=mean(pnl[ix]<-1.e-10)))
                    if q==0 and ph!='all':
                        for k in np.unique(g):
                            i=t[g==k];clusters.append(dict(**tag,group=k,n=len(i),start=ds[i[0]],end=ds[i[-1]+d+h],ret=mean(path[i,0,0]),down=mean(Y[i,0,3]),log=mean(pnl[g==k])))
                        for a,i in enumerate(t):
                            events.append(dict(**tag,group=g[a],i=i,day=ds[i],end=ds[i+h+d],ret=ret[a],log=pnl[a],low=path[i,0,1],bear=net[a],peer=path[i,1,0]))
    for k,r in [('summary',allrows),('clusters',clusters),('events',events)]:rowsave(F25,k+'.csv',r)
    finish(F25,dict(forward=0,events=len(events)));print(verified(F25))
if __name__=='__main__':run()

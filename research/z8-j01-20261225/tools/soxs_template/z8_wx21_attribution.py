"""WX21D. Test the apparent portfolio-level result against clustered episodes and other risk sources."""
from .z8_wx21_ledger import *
audit21=dest21('attribution')
def protoD():
    p=read_json(book21/'protocol.json')
    p.update(strategy_id='Z8.WX21D-attribution',data_visibility=dict(c=verified(book21),a=verified(tape21),inventory=verified(ledger.out),script=digest(Path(__file__))),
        variants={'Z8.WX21D-'+q+'@1.0.0':q for q in ['whole','self','rest','direction','pnl','trough','shift','isolate','oldlots']})
    p['parameters'].update(reason='在WX21C已经看到加密首报对组合是否亏损的AUC较高。只做事后反证。各比较都用同一组既有账本分解，分别看本仓、另外两仓和全组合。移除某腿是加法归因，不重新投资或调拨，不冒充可交易替代方案。考察期末亏损、亏损幅度和期内最低累计值三项，按重叠簇逐一撤回；另算每簇第一次及逐年度剔除，避免用两个相交事件重复证明有效。',
       negatives='反事实日历检验。保持原分数和事件间距，在各入篮时期内部把整个起点序列循环平移，取同样21期完整路径；不拼接未来收益。每期错开至少22个共同交易期，固定种子10000次，比较组合亏损AUC。属于描述性安慰剂，行情非平稳，不能当成独立样本。10项以上搜索后的96项Bonferroni保守校正。若损失强度、首簇、分段、邻域、校正检验均不支持，不新增防守。',
       residual='原加密五次退出缺口逐币列示，按首报前一窗口尚余单位与原委托锚价交叉核对。未平按锚价计，收盘名义按原估值，不相加。未平仍在实仓中。原始终窗余量仅事后核对，不入预测。')
    return p
def diagnostics(x,Y):
    end=Y[:,-1];w=Y.min(1)
    return dict(n=len(end),losers=int((end<-1.e-10).sum()),auc=perf21(-end,x),severity=metric21(x,-end),low=metric21(x,-w),meanLog=end.mean(),trough=w.mean(),netMedian=np.median(end))
def placebo(x,i,P):
    # Independent within-era rotations of all starts. All return windows remain contiguous and inside their own era.
    rng=np.random.default_rng(261222);m=10000
    y=np.zeros((m,len(i)),bool);T=P.sum(1)
    for lo,hi in [(504,982),(982,1300)]:
        mask=(i>=lo)&(i<hi)
        if not mask.any():continue
        num=hi-lo-21
        k=(i[mask]-lo+rng.integers(22,num-21,(m,1)))%num+lo
        y[:,mask]=T[k+22]-T[k+1]<-1.e-10
    wins=(x[:,None]>x[None,:]).astype(float)+.5*(x[:,None]==x[None,:])
    area=((y@wins)*(~y)).sum(1);den=y.sum(1)*(~y).sum(1)
    return area[den>0]/den[den>0]
def run():
    audit21.mkdir(exist_ok=True);freeze(audit21,protoD());print('sealed',flush=True)
    z=dict(np.load(tape21/'clock.npz'));obs=data(book21,'exposure');rows=[];tot=[];shift=[];ex=[];old=[];waves=[]
    for c in cost:
        P=z[c+'Power'];a=inputs(c)[1]
        np.testing.assert_allclose(a['oldlots'][1:,:,0],a['oldlots'][:-1,:,5],atol=1.e-8)
        for tags,group0,gp in slices21([q for q in obs if q['cost']==c and q['lag']=='0']):
            if tags['apart']:continue
            x=np.array([float(r['race'])for r in group0]);i=np.array([int(r['i'])for r in group0])
            name=tags['name'];j=names21.index(name)
            path=P[i[:,None]+np.arange(1,23)]-P[i+1,None,:]
            total=path.sum(2);own=path[:,:,j];rest=total-own
            np.testing.assert_allclose(total[:,-1],[float(r['portfolio'])for r in group0],atol=1.e-10)
            d=dict(cost=c,name=name,k=tags['k'],phase=tags['phase'])
            for lab,V in [('whole',total),('self',own),('rest',rest),('crypto',path[:,:,0]),('semi',path[:,:,1]),('third',path[:,:,2])]:
                for group,ix in [('each',np.ones(len(i),bool)),('once',np.r_[True,np.diff(gp)>0])]:
                    tot.append(dict(**d,view=lab,sample=group,groups=len(set(gp)),**diagnostics(x[ix],V[ix])))
            if tags['phase']!='all':continue
            details=diagnostics(x,total)
            if details['auc']is not None and tags['k']=='2.0':
                val=placebo(x,i,P);n=len(val)
                if n:
                    pv=(1+sum(val>=details['auc']-1.e-9))/(n+1)
                    shift.append(dict(**d,obs=details['auc'],med=np.median(val),q95=np.quantile(val,.95),n=n,p=pv,adjusted=min(1.,96*pv)))
            if tags['k']!='2.0':continue
            for u,t in enumerate(i):
                p=path[u,-1];g=group0[u];day=g['day']
                rows.append(dict(**d,day=day,i=t,era=g['phase'],cluster=gp[u],race=x[u],first=g['label'],crypto=p[0],semi=p[1],third=p[2],whole=p.sum(),other=rest[u,-1],low=total[u].min(),joint=(p<-1.e-10).sum()))
                if j==0:
                    units=a['oldlots'][t-1,:,5];units0=a['oldlots'][t-1,:,0];held=a['held'][t-1]
                    np.testing.assert_allclose(abs(held).sum()/size,float(g['now']),atol=1.e-8)
                    old.append(dict(cost=c,day=day,era=g['phase'],held=abs(held).sum(),late=float(g['due'])*size,finalLeft=float(g['finalLeft'])*size,
                          **{s:units[v]for v,s in enumerate(['BTC','ETH','SOL','HYPE'])},netNext=float(g['net1'])*size,net5=(z[c+'Net'][t+5,0]-z[c+'Net'][t,0])*size))
            for k in set(gp):
                sel=gp==k
                waves.append(dict(**d,cluster=k,start=z['dates'][i[sel].min()],end=z['dates'][i[sel].max()+22],n=sel.sum(),loss=(total[sel,-1]<0).sum(),avg=total[sel,-1].mean(),score=x[sel].mean()))
            for field,vals in [('cluster',gp),('year',np.array([r['day'][:4]for r in group0]))]:
                for u in sorted(set(vals)):
                    pick=vals!=u
                    if pick.any():ex.append(dict(**d,drop=field,value=u,**diagnostics(x[pick],total[pick])))
    for n,b in [('episodes',rows),('totals',tot),('shift',shift),('omit',ex),('left',old),('clusters',waves)]:rowsave(audit21,n+'.csv',b)
    finish(audit21,dict(rows=len(tot),forward=0));print(verified(audit21))
if __name__=='__main__':run()

"""WX21C. Compare only still-unresolved notices; align price and J01 account clocks."""
from .z8_wx21_race import *
def protoC():
    p=read_json(risk21/'protocol.json')
    p.update(strategy_id='Z8.WX21C-inventory',data_visibility=dict(forecasts=verified(risk21),source=verified(tape21),script=digest(Path(__file__))),
        variants={'Z8.WX21C-'+q+'@1.0.0':q for q in ['same','open','late','loss','adverse','exposure','matched','liquidity','retention']})
    p['parameters'].update(ledger='保留首报与一、五期后尚未决出的样本，按同一批首报的原分数与重算分数配对。后续走势终点仍为首报后第22个共同日；市场和分仓从观察后下一收盘至固定终点。记录此前已发生的最低收盘、期间最低净贡献及后续亏损，分阶段分成本。金额按7.5万U。已申请的卖出未及时成交名义取各自时钟已完成退出请求减已确认，另核最终留存量，后者只作复核不进信号。V7名义代理。筛选从未使用未来标签选择已发生预警。历史模拟，无实单。',
        diagnostic='WX21B后专门核对第5期看似较高的排序。以原首报得分在完全相同仍待判样本上的表现为参照，分开报告样本留存与信息更新。高分是否对应实际市场负收益、分仓负贡献与更大下探，排名看AUC和可比事件对一致率。若实际更危险的分数只对应已经发生的下跌，或原策略已缩仓，不据此做新的防守。另列已无仓位、卖出余量、火和土的状态，不拟合新阈值。')
    return p
def metric21(x,a):
    # Higher score should correspond to larger losses. Tied outcomes do not identify a ranking.
    mask=a[:,None]>a[None,:]+1.e-10
    u=x[:,None]-x[None,:]
    return mean((u[mask]>0)+.5*(u[mask]==0))
def perf21(y,x):
    return auc((y>1.e-10).astype(float),x)
def records21(O,rs):
    index={(r['name'],r['i'],r['k']):r for r in rs if r['lag']=='0'}
    out=[]
    for r in rs:
        name=r['name']
        if name not in names21[:3]:continue
        j=names21.index(name);t=int(r['i']);lag=int(r['lag']);u=t+lag;T=u+1;v=t+22;first=int(r['first'])
        assert first>lag and v<=1300
        ref=index[name,r['i'],r['k']]
        P=O[name+'D2.0'][:,3];start=t+1
        for c in cost:
            gross=O[c+'Gross'][:,j];power=O[c+'Power'][:,j];net=O[c+'Net'][:,j]
            roles=O[c+'Roles'][u,j];due=O[c+'Due'][u,j]
            lo=lambda p,i,h:np.min(p[i:h+1]-p[i])
            q=dict(**r,cost=c,score0=ref['race'],clock0=ref['clock'],oldNotional=gross[t],now=gross[u],after=gross[T],
              net=net[u]-net[t],net1=net[T]-net[u],empty=int(gross[u]<=1.e-9),reduced=int(net[u]-net[t]<-1.e-9),
              due=due,unfilled=int(due>1.e-9),finalLeft=O[c+'Old'][u]if j==0 else None,
              **dict(zip(['water','wood','fire','earth','metal'],roles)),kept=O[c+'Keep'][u,j],
              beforeMarket=np.expm1(P[T]-P[start]),beforeLow=np.expm1(lo(P,start,T)),ret=np.expm1(P[v]-P[T]),
              marketLow=np.expm1(lo(P,T,v)),earlyLog=power[T]-power[start],earlyLow=lo(power,start,T),
              leg=power[v]-power[T],legLow=lo(power,T,v),legAll=power[v]-power[start],
              portfolio=O[c+'Power'][v].sum()-O[c+'Power'][T].sum(),down=int(power[v]-power[T]<-1.e-10),
              ready=int(first>lag+1),already=int(np.argmin(power[start:v+1])<=lag))
            assert abs(q['earlyLog']+q['leg']-q['legAll'])<1.e-10
            out.append(q)
    return out
def run():
    book21.mkdir(exist_ok=True);freeze(book21,protoC());print('sealed',flush=True)
    O=dict(np.load(tape21/'clock.npz'));raw=data(risk21,'predictions')
    out=records21(O,raw);summ=[];scores=[];delta=[];flags=[];cuts=[]
    for c in cost:
        for tags,obs,gp in slices21([r for r in out if r['cost']==c]):
            val=lambda n:np.asarray([float(q[n])for q in obs])
            y=val('spread');ref=val('score0');new=val('race')
            common=dict(cost=c,**tags,groups=len(set(gp)),positive=y.sum())
            key='oldNotional now after net net1 empty reduced unfilled due water wood fire earth metal beforeMarket beforeLow ret marketLow earlyLog earlyLow leg legLow legAll portfolio down ready already'.split()
            summ.append(dict(**common,**{x:val(x).mean()for x in key}))
            for a in ['score0','race','clock','space','daily']:
                x=val(a);b=(y-x)**2
                scores.append(dict(**common,score=a,brier=b.mean(),auc=auc(y,x),marketLoss=perf21(-val('ret'),x),accountLoss=perf21(-val('leg'),x),
                    navLoss=perf21(-val('portfolio'),x),pathPrice=metric21(x,-val('marketLow')),pathBook=metric21(x,-val('legLow')),
                    lossSize=metric21(x,-val('leg')),returnSize=metric21(x,-val('ret')),earlier=metric21(x,-val('earlyLow')),earlierPrice=metric21(x,-val('beforeLow'))))
            if tags['apart']:continue
            if tags['lag']!='0'and c=='main':
                diff=(y-ref)**2-(y-new)**2
                b=band21(diff,gp);b.pop('groups')
                delta.append(dict(**common,before=auc(y,ref),after=auc(y,new),gain=diff.mean(),**b))
            if tags['k']!='2.0':continue
            for role in ['unfilled','empty','fire','earth','metal','water','wood','reduced','ready','label']:
                for label,sub in grouped(obs,role).items():
                    measure=lambda key:np.mean([float(q[key])for q in sub])
                    flags.append(dict(cost=c,phase=tags['phase'],name=tags['name'],lag=tags['lag'],role=role,value=label[0],n=len(sub),
                      **{key:measure(key)for key in 'now net spread race ret marketLow earlyLog earlyLow leg legLow down'.split()}))
            if tags['phase']=='all'and tags['lag']=='0':
                for a in ['race','clock']:
                    for yr in sorted(set(q['day'][:4] for q in obs)):
                        ix=np.array([q['day'][:4]!=yr for q in obs])
                        if not ix.any():continue
                        x=val(a)[ix]
                        cuts.append(dict(cost=c,asset=tags['name'],drop=yr,model=a,n=len(x),brier=((y[ix]-x)**2).mean(),auc=auc(y[ix],x),loss=perf21(-val('leg')[ix],x),size=metric21(x,-val('legLow')[ix])))
    for n,v in [('exposure',out),('summary',summ),('accuracy',scores),('update',delta),('roles',flags),('exclude',cuts)]:rowsave(book21,n+'.csv',v)
    finish(book21,dict(n=len(out),models=methods21,forward=0));print(verified(book21))
if __name__=='__main__':run()
